"""Shared mastery, weakness and scoring value objects.

These encode the fixed adaptive-training decisions that both the professor
content pipeline and the student engine must agree on. The engine itself --
roulette selection, BKT updates, weakness updates -- lives behind
``app.adaptive``.

Changes here affect both workflows and should be made deliberately.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.enums import Difficulty, MasteryBand

#: Student question scores are on a 0-100 scale.
MIN_SCORE = 0.0
MAX_SCORE = 100.0

#: All subtopic weaknesses start equal, so the first roulette draw is uniform. Halfway, not at
#: the maximum (ADR-096): a wrong answer can then raise a subtopic above the untouched ones, so
#: the roulette is drawn toward a mistake rather than only away from right answers.
INITIAL_SUBTOPIC_WEAKNESS = 0.5
#: The highest a weakness can reach: a subtopic answered wrong every time.
MAX_SUBTOPIC_WEAKNESS = 1.0

#: Boundaries on BKT P(known) separating low / medium / high mastery.
LOW_MASTERY_CEILING = 0.45
MEDIUM_MASTERY_CEILING = 0.85

#: Sequential topic progression (ADR-047): a topic retires once its mastery
#: reaches this, and the next topic in curriculum position order becomes
#: current. Set above MEDIUM_MASTERY_CEILING (ADR-094) so auto mode, like a
#: focused run, reaches HARD before moving on: with the default BKT parameters
#: only a correct answer given at mastery >= 0.85 (a HARD question) crosses 0.95.
#: Was 0.60 (docs/ADAPTIVE_TUNING_README.md).
TOPIC_ADVANCE_CEILING = 0.95


class BKTParameters(BaseModel):
    """Bayesian Knowledge Tracing parameters for one topic."""

    p_init: float = Field(default=0.1, ge=0.0, le=1.0)
    p_learn: float = Field(default=0.03, ge=0.0, le=1.0)
    p_guess: float = Field(default=0.3, ge=0.0, le=1.0)
    #: 0.15, not 0.05 (ADR-095): at 0.05 one wrong answer read as near-proof the student never
    #: knew the topic and sent mastery from 0.57 back to 0.11.
    p_slip: float = Field(default=0.15, ge=0.0, le=1.0)


DEFAULT_BKT_PARAMETERS = BKTParameters()

#: Evidence weight by the answered question's difficulty (ADR-098). A hard question is easier
#: to miss (more slip) and harder to guess (less guess), so a right answer to it raises mastery
#: more and a wrong one lowers it less. MEDIUM is the default. The guess here is used only when
#: the question's format is unknown; otherwise :func:`bkt_parameters_for` takes it from the
#: format (ADR-099).
BKT_PARAMETERS_BY_DIFFICULTY: dict[Difficulty, BKTParameters] = {
    Difficulty.EASY: BKTParameters(p_slip=0.10, p_guess=0.35),
    Difficulty.MEDIUM: DEFAULT_BKT_PARAMETERS,
    Difficulty.HARD: BKTParameters(p_slip=0.25, p_guess=0.20),
}


#: The lowest guess for an answer the student writes rather than picks (code, output, a number,
#: an ordering), by difficulty (ADR-099). Blind chance is near zero, but partial knowledge still
#: gets some right, more often on an easy question.
CONSTRUCTED_GUESS: dict[Difficulty, float] = {
    Difficulty.EASY: 0.15,
    Difficulty.MEDIUM: 0.10,
    Difficulty.HARD: 0.05,
}


def bkt_parameters_for(
    difficulty: Difficulty | str | None, chance: float | None = None
) -> BKTParameters:
    """The BKT parameters for an answer to a question of ``difficulty``; medium if unknown.

    ``chance`` is the format's blind-guess rate (0.5 for true/false, 1/options for one-answer
    multiple choice, 0 for a written answer); the guess is that, but never below the written-
    answer floor for the difficulty (ADR-099). ``None`` (format unknown) keeps the guess of
    :data:`BKT_PARAMETERS_BY_DIFFICULTY`.
    """
    try:
        level = Difficulty(difficulty) if difficulty is not None else Difficulty.MEDIUM
    except ValueError:
        level = Difficulty.MEDIUM
    params = BKT_PARAMETERS_BY_DIFFICULTY[level]
    if chance is None:
        return params
    guess = max(min(chance, 0.5), CONSTRUCTED_GUESS[level])
    return params.model_copy(update={"p_guess": guess})


def score_from_tests(passed_tests: int, total_tests: int) -> float:
    """Return the 0-100 score for a testable programming question.

    ``passed_tests / total_tests * 100``.

    Raises:
        ValueError: if ``total_tests`` is not positive, or ``passed_tests`` is
            negative or exceeds ``total_tests``.
    """
    if total_tests <= 0:
        raise ValueError("total_tests must be greater than zero")
    if passed_tests < 0:
        raise ValueError("passed_tests cannot be negative")
    if passed_tests > total_tests:
        raise ValueError("passed_tests cannot exceed total_tests")
    return passed_tests / total_tests * MAX_SCORE


def mastery_band(p_known: float) -> MasteryBand:
    """Map a BKT mastery probability onto a coarse band.

    Raises:
        ValueError: if ``p_known`` is outside ``[0, 1]``.
    """
    if not 0.0 <= p_known <= 1.0:
        raise ValueError("p_known must be within [0, 1]")
    if p_known < LOW_MASTERY_CEILING:
        return MasteryBand.LOW
    if p_known < MEDIUM_MASTERY_CEILING:
        return MasteryBand.MEDIUM
    return MasteryBand.HIGH


#: Fixed decision: low mastery -> easy, medium -> medium, high -> hard.
BAND_TO_DIFFICULTY: dict[MasteryBand, Difficulty] = {
    MasteryBand.LOW: Difficulty.EASY,
    MasteryBand.MEDIUM: Difficulty.MEDIUM,
    MasteryBand.HIGH: Difficulty.HARD,
}


def difficulty_for_mastery(p_known: float) -> Difficulty:
    """Return the difficulty a student at mastery ``p_known`` should receive."""
    return BAND_TO_DIFFICULTY[mastery_band(p_known)]
