"""Programmatic blueprint questions: the LLM writes ``generate(seed)``, the executor makes K copies.

ADR-086 (generalising ADR-080 point 3). For a blueprint whose ``mode`` is ``programmatic`` the
model does not write the question; it writes a program whose ``generate(seed)`` prints one JSON
object -- ``prompt``, the blueprint's ``stimulus`` (any kind: none, table, diagram, chart, code
or svg), the response fields and ``explanation``. The configured sandboxed executor runs it for
K seeds under a short timeout and an output cap (:func:`app.figures.computed.run_once`). Every
copy is validated by the blueprint's composed draft model
(:func:`app.assessment.blueprints.compose_draft_model`) and by the full four-stage deterministic
validator, and the copies must differ from each other. A program that fails is repaired once
with its errors, or rejected -- never stored.

An ``svg`` stimulus is printed as SVG text and stored as a file (:func:`app.stimuli.storage.
save_svg`); the question and its ``question_variants`` rows hold only the key. Every other
stimulus is stored inline, exactly as a ``direct`` draft stores it.

:func:`generate_programmatic_question` is the single entry point, so it can move to a job queue.
Legacy computed-figure styles (``app.generation.computed``) share the limits, the program
contract's allowlist and :func:`regenerate_copy` with this module.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from pydantic import Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.blueprints import QuestionBlueprint, compose_draft_model, get_blueprint
from app.config import Settings, get_settings
from app.domain.questions import (
    GenerationAttempt,
    Question,
    QuestionCheck,
    QuestionValidationReport,
)
from app.errors import DomainRuleError, NotFoundError
from app.figures.computed import RunLimits, program_problems, run_once
from app.generation.attempts import QuestionReview, QuestionValidator, generate_with_retries
from app.generation.base import DESCRIPTOR
from app.generation.schemas import (
    TAXONOMY_KEYS,
    TaxonomyClaim,
    blueprint_columns,
    blueprint_content,
    scoring_kind_for,
)
from app.generation.spec import QuestionSpec, TaxonomyClaimOutcome
from app.llm import StructuredLLMClient, get_structured_client
from app.persistence.models import CurriculumVersionRow, QuestionRow, QuestionVariantRow
from app.stimuli.storage import save_svg, svg_key, svg_problems
from graders import get_executor
from graders.executors.base import Executor

#: The executor's language id for generated programs.
PROGRAM_LANGUAGE = "python"
#: Standard-library modules a program may import besides ``settings.executor_packages``:
#: computation and text only -- nothing that reaches files, processes, the network or the clock.
STDLIB_MODULES = frozenset(
    {
        "math",
        "cmath",
        "random",
        "statistics",
        "json",
        "io",
        "itertools",
        "functools",
        "collections",
        "heapq",
        "bisect",
        "fractions",
        "decimal",
        "string",
        "re",
        "textwrap",
        "dataclasses",
        "typing",
        "enum",
        "copy",
        "operator",
        "__future__",
    }
)
#: The first call plus one repair with the errors (repaired once or rejected).
MAX_PROGRAM_ATTEMPTS = 2
#: The check names this module adds to a report (labelled in ``attempts.CHECK_LABELS``).
PROGRAM_CHECK = "programmatic_program"
DISTINCT_CHECK = "programmatic_copies_distinct"


class ProgramDraft(TaxonomyClaim):
    """What the model returns for a programmatic question: a program, not a question."""

    program: str = Field(
        min_length=1,
        description="The complete program text. It defines generate(seed) as instructed.",
    )
    notes: str = Field(
        default="",
        description="Optional: one or two sentences on what varies between seeds.",
    )


#: The legacy name (``app.generation.computed``); the same model.
ComputedProgramDraft = ProgramDraft


def limits_from_settings(settings: Settings) -> RunLimits:
    return RunLimits(
        language=PROGRAM_LANGUAGE,
        timeout_s=settings.computed_figure_timeout_seconds,
        max_output_bytes=settings.computed_figure_max_output_bytes,
        max_source_chars=settings.computed_figure_max_program_chars,
    )


def copy_seeds(copies: int) -> list[int]:
    """The seeds the copies are made with: fixed, so a program reruns to the same copies."""
    return list(range(1, copies + 1))


def allowed_modules(settings: Settings) -> frozenset[str]:
    return STDLIB_MODULES | frozenset(settings.executor_packages)


# --- the program contract --------------------------------------------------------------------

#: What ``stimulus`` is in the printed object of an ``svg`` blueprint: the SVG text itself,
#: replaced by its storage key before the copy is validated.
_SVG_PRINTED = {
    "type": "object",
    "properties": {
        "kind": {"const": "svg"},
        "svg": {"type": "string", "description": "The SVG document text."},
        "alt": {
            "type": "string",
            "description": "What the figure shows, in words, with the values a reader needs, "
            "without stating the answer.",
        },
        "caption": {"type": "string", "default": ""},
    },
    "required": ["kind", "svg", "alt"],
}

_SVG_DRAWING = """- Draw with matplotlib (`matplotlib.use("Agg")`,
  `plt.rcParams["svg.fonttype"] = "none"`), save with `fig.savefig(buffer, format="svg")`
  into an `io.StringIO`, then `plt.close(fig)` (or write the SVG text yourself); few points,
  no embedded images, no scripts. Label every axis, series and node the question refers to.
- The figure must be needed to answer, and must not show the answer."""


def printed_schema(blueprint: QuestionBlueprint) -> dict[str, Any]:
    """The JSON Schema of the object ``generate(seed)`` prints for ``blueprint``."""
    schema = compose_draft_model(blueprint).model_json_schema()
    properties = {
        name: prop
        for name, prop in schema.get("properties", {}).items()
        if name not in TAXONOMY_KEYS
    }
    defs = dict(schema.get("$defs", {}))
    if blueprint.stimulus == "svg":
        # The program prints SVG text, never the storage key the stored stimulus holds.
        properties["stimulus"] = _SVG_PRINTED
        defs.pop("SvgStimulus", None)
    required = [name for name in schema.get("required", []) if name in properties]
    return {"properties": properties, "required": required, "$defs": defs}


def program_instructions(blueprint: QuestionBlueprint, settings: Settings | None = None) -> str:
    """The contract a programmatic blueprint's program must meet, appended to the prompt."""
    settings = settings or get_settings()
    fields = json.dumps(printed_schema(blueprint), ensure_ascii=False)
    seeds = copy_seeds(settings.computed_figure_copies)
    packages = ", ".join(settings.executor_packages) or "none"
    stdlib = ", ".join(sorted(STDLIB_MODULES - {"__future__"}))
    cap_kb = settings.computed_figure_max_output_bytes // 1024
    timeout = settings.computed_figure_timeout_seconds
    if blueprint.stimulus == "none":
        stimulus = "- Print no `stimulus`: the prompt is the whole question."
    elif blueprint.stimulus == "svg":
        stimulus = (
            '- `stimulus` is {"kind": "svg", "svg": <the SVG text>, "alt", "caption"}.\n'
            + _SVG_DRAWING
        )
    else:
        stimulus = (
            f'- `stimulus` is a {blueprint.stimulus} object exactly as in the schema below '
            f'(with "kind": "{blueprint.stimulus}"), built from the same data as the answer.'
        )
    return f"""--- program ---
Do not write the question itself. Write a program that writes it, and put the program in
`program`; put topic_id and subtopic_ids in your reply beside it.

The program defines a top-level function `generate(seed)`. It is run once for each of the seeds
{seeds}. Each call must:
- make its own data from the seed (`rng = random.Random(seed)`), so every seed gives a
  DIFFERENT version of equal difficulty -- copies that are identical are rejected;
- compute the answer fields from the same data the student is shown, so the key always matches;
- print exactly ONE line: `print(json.dumps(result))`, and print nothing else.
{stimulus}

The printed object (JSON Schema):
{fields}

Limits -- a program that breaks one is rejected:
- Imports: only {packages}, and the standard modules {stdlib}.
- No network, no files (no open(), never write to a path), no subprocesses, no sleeping, no
  input.
- Each call must finish within {timeout:g} seconds: no large loops or simulations; keep data
  small.
- Output at most {cap_kb} KB.
--- end program ---"""


# --- running and checking copies -------------------------------------------------------------


@dataclass(frozen=True)
class ProgramCopy:
    """One checked copy: its content (stimulus with an SVG key, never SVG text) and columns."""

    seed: int
    content: dict[str, Any]
    prompt: str
    reference_solution: str | None
    tests: str | None
    #: The SVG text to store under ``content["stimulus"]["file"]``; ``None`` for other stimuli.
    svg: str | None = None


@dataclass(frozen=True)
class ProgrammaticRun:
    copies: list[ProgramCopy] = field(default_factory=list)
    #: Why the program cannot be used, as sentences for the repair prompt. Empty when usable.
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def check_program_copy(
    raw: dict[str, Any],
    *,
    seed: int,
    blueprint: QuestionBlueprint,
    taxonomy: dict[str, Any],
    course_id: int,
) -> tuple[ProgramCopy | None, list[str]]:
    """Validate one printed object as a copy of ``blueprint``: its SVG (stored by key, not
    written yet), then the blueprint's composed draft model."""
    where = f"seed {seed}"
    fields = {key: value for key, value in raw.items() if key not in TAXONOMY_KEYS}
    svg: str | None = None
    if blueprint.stimulus == "svg":
        stimulus = fields.get("stimulus")
        if not isinstance(stimulus, dict):
            return None, [
                f'{where}: "stimulus" must be an object with "kind": "svg", "svg", "alt" and '
                '"caption"'
            ]
        problems = svg_problems(stimulus.get("svg"))
        if problems:
            return None, [f'{where}: "stimulus.svg": {problem}' for problem in problems]
        svg = stimulus["svg"]
        fields["stimulus"] = {
            "kind": "svg",
            "file": svg_key(course_id, svg),
            "alt": stimulus.get("alt"),
            "caption": stimulus.get("caption", ""),
        }
    try:
        draft = compose_draft_model(blueprint).model_validate({**fields, **taxonomy})
    except ValidationError as error:
        return None, [
            f"{where}: field '{'.'.join(str(part) for part in item['loc']) or '(object)'}': "
            f"{item['msg']}"
            for item in error.errors()
        ]
    content = blueprint_content(blueprint, draft)
    prompt, reference_solution, tests = blueprint_columns(blueprint, content)
    return ProgramCopy(seed, content, prompt, reference_solution, tests, svg), []


def run_blueprint_program(
    source: str,
    *,
    seeds: list[int],
    blueprint: QuestionBlueprint,
    taxonomy: dict[str, Any],
    course_id: int,
    executor: Executor,
    limits: RunLimits,
    modules: frozenset[str],
) -> ProgrammaticRun:
    """Check, run and validate the program for every seed. Usable only if every copy is.

    Stops at the first failing seed: one failure already means a repair, and a slow program
    should not be waited for K times.

    Raises:
        graders.ExecutorError: the executor could not run it at all.
    """
    static = program_problems(source, allowed_modules=modules, max_chars=limits.max_source_chars)
    if static:
        return ProgrammaticRun(problems=static)
    copies: list[ProgramCopy] = []
    for seed in seeds:
        raw, problems = run_once(source, seed, executor=executor, limits=limits)
        if raw is not None:
            copy, problems = check_program_copy(
                raw, seed=seed, blueprint=blueprint, taxonomy=taxonomy, course_id=course_id
            )
            if copy is not None:
                copies.append(copy)
        if problems:
            return ProgrammaticRun(copies=copies, problems=problems)
    return ProgrammaticRun(copies=copies)


def program_check(run: ProgrammaticRun) -> QuestionCheck:
    return QuestionCheck(
        name=PROGRAM_CHECK,
        passed=run.ok,
        detail=f"the program ran for {len(run.copies)} seed(s) and printed valid copies"
        if run.ok
        else "the program must run for every seed and print one valid question",
        evidence=None if run.ok else " ".join(run.problems),
    )


def distinct_check(copies: list[ProgramCopy]) -> QuestionCheck:
    """Every copy differs from every other: a program that ignores its seed is rejected."""
    repeats = [
        f"seed {later.seed} repeats seed {earlier.seed}"
        for index, later in enumerate(copies)
        for earlier in copies[:index]
        if later.content == earlier.content
    ]
    return QuestionCheck(
        name=DISTINCT_CHECK,
        passed=not repeats,
        detail="Every seed produces a different copy",
        evidence=(
            "; ".join(repeats) + ". Make the data depend on seed (random.Random(seed)) so each "
            "copy is a different version."
        )
        if repeats
        else None,
    )


def _with_copy(question: Question, copy: ProgramCopy) -> Question:
    return question.model_copy(
        update={
            "prompt": copy.prompt,
            "reference_solution": copy.reference_solution,
            "tests": copy.tests,
            "content": {**(question.content or {}), **copy.content},
        }
    )


def _store_svg(course_id: int, copy: ProgramCopy) -> None:
    if copy.svg is not None:
        key = save_svg(course_id, copy.svg)
        if key != copy.content["stimulus"]["file"]:  # pragma: no cover - same hash function
            raise DomainRuleError("An SVG stimulus could not be stored.", detail=key)


# --- generation ------------------------------------------------------------------------------


@dataclass
class ProgrammaticQuestionResult:
    """What one call produced. ``row`` is ``None`` when the program was rejected."""

    row: QuestionRow | None
    attempts: list[GenerationAttempt]
    #: Why the last attempt was rejected; empty when ``row`` is stored.
    problems: list[str] = field(default_factory=list)
    #: The stored copies, in ordinal order (empty when rejected).
    variants: list[QuestionVariantRow] = field(default_factory=list)


def generate_programmatic_question(
    session: Session,
    spec: QuestionSpec,
    *,
    version: CurriculumVersionRow,
    system: str,
    prompt: str,
    client: StructuredLLMClient | None = None,
    validator: QuestionValidator | None = None,
    review: QuestionReview | None = None,
    executor: Executor | None = None,
    sources: list[dict[str, object]] | None = None,
    round_id: int | None = None,
    personalization_context: dict[str, object] | None = None,
) -> ProgrammaticQuestionResult:
    """Ask for a ``generate(seed)`` program for ``spec.blueprint_id``, make K copies, store the
    question and its copies.

    ``system`` and ``prompt`` are the ordinary generation prompt for ``spec``
    (``BaseQuestionGenerator.prepare``, which renders the blueprint's instruction); the program
    contract (:func:`program_instructions`) is appended here. ``review`` is the round's judge
    hook, run on copy 0 once the program and every copy pass.

    Stores (flushes, does not commit) only a usable result: a :class:`QuestionRow` with copy 0
    as ``content`` and ``blueprint_id`` set, ``status`` from the validation report,
    ``style_id`` / ``round_id`` / ``target_subtopic_id`` from the spec, the program in
    ``figure_program``, every SVG as a file, and one :class:`QuestionVariantRow` per seed.

    Raises:
        DomainRuleError: the spec names no programmatic blueprint, or the curriculum version
            belongs to no course (copies are stored per course).
        graders.ExecutorError: the executor could not run programs at all (not the program's
            fault, so no repair is spent on it).
        MalformedModelOutputError: every reply was unreadable.
    """
    from app.validation import get_question_validator

    blueprint = get_blueprint(spec.blueprint_id or "") if spec.blueprint_id else None
    if blueprint is None or blueprint.mode != "programmatic":
        raise DomainRuleError(
            "Only a programmatic blueprint is generated by a program.",
            detail=f"Spec blueprint is {spec.blueprint_id!r}.",
        )
    if version.course_id is None:
        raise DomainRuleError(
            "Programmatic questions need a course.",
            detail=f"Curriculum version {version.id} belongs to no course.",
        )
    course_id = version.course_id
    settings = get_settings()
    limits = limits_from_settings(settings)
    seeds = copy_seeds(settings.computed_figure_copies)
    modules = allowed_modules(settings)
    runner = executor or get_executor()
    checker = validator or get_question_validator(session)
    client = client or get_structured_client()
    asking = f"{prompt}\n\n{program_instructions(blueprint, settings)}"

    #: The last attempt's run; the loop stops on the first clean attempt.
    last: dict[str, ProgrammaticRun] = {"run": ProgrammaticRun(problems=["no program was run"])}

    def build(draft: TaxonomyClaim, outcome: TaxonomyClaimOutcome) -> Question:
        assert isinstance(draft, ProgramDraft)
        taxonomy = {"topic_id": draft.topic_id, "subtopic_ids": list(draft.subtopic_ids)}
        run = run_blueprint_program(
            draft.program,
            seeds=seeds,
            blueprint=blueprint,
            taxonomy=taxonomy,
            course_id=course_id,
            executor=runner,
            limits=limits,
            modules=modules,
        )
        last["run"] = run
        first = run.copies[0] if run.ok and run.copies else None
        content: dict[str, Any] = {**taxonomy, **first.content} if first else {}
        if sources is not None:
            content["sources"] = sources
        content["model"] = client.description
        # Shown back to the model on a repair (``render_draft``); moved to its own column on
        # storage, so it never reaches a student through ``content``.
        content["program"] = draft.program
        return Question(
            curriculum_version_id=spec.curriculum_version_id,
            topic_id=outcome.storable_topic_id,
            subtopic_ids=outcome.storable_subtopic_ids,
            kind=scoring_kind_for(spec.question_type),
            question_type=spec.question_type,
            blueprint_id=blueprint.id,
            difficulty=spec.difficulty,
            # A failed run has no copy; the attempt is recorded and repaired, never stored.
            prompt=first.prompt if first else "(the program made no usable copy)",
            reference_solution=first.reference_solution if first else None,
            tests=first.tests if first else None,
            spec=spec.stored(),
            content=content,
            generator_kind=DESCRIPTOR.kind,
            generator_name=DESCRIPTOR.name,
            generator_version=DESCRIPTOR.version,
            personalization_context=personalization_context,
        )

    class _CopiesValidator:
        """The program check, the full validator on every copy, then "copies differ"."""

        def validate(self, question: Question) -> QuestionValidationReport:
            run = last["run"]
            if not run.ok or not run.copies:
                return QuestionValidationReport(checks=[program_check(run)])
            report = checker.validate(question)
            checks = [program_check(run), *report.checks]
            for copy in run.copies[1:]:
                for check in checker.validate(_with_copy(question, copy)).checks:
                    if not check.passed:
                        checks.append(
                            check.model_copy(
                                update={"detail": f"seed {copy.seed}: {check.detail}"}
                            )
                        )
            checks.append(distinct_check(run.copies))
            return report.model_copy(update={"checks": checks})

    question, attempts = generate_with_retries(
        client,
        system=system,
        prompt=asking,
        response_model=ProgramDraft,
        version=version,
        build_question=build,
        validator=_CopiesValidator(),
        review=review,
        max_attempts=MAX_PROGRAM_ATTEMPTS,
    )
    run = last["run"]
    final = attempts[-1] if attempts else None
    if final is None or not final.usable or not run.ok or not run.copies:
        problems = list(run.problems)
        if final is not None:
            problems += [
                f"{check.detail or check.name}: {check.evidence}"
                if check.evidence
                else (check.detail or check.name)
                for check in final.failed_checks
                if check.name != PROGRAM_CHECK
            ]
            if final.detail:
                problems.append(final.detail)
        return ProgrammaticQuestionResult(row=None, attempts=attempts, problems=problems)

    from app.generation.service import GenerationService
    from app.persistence.repositories import QuestionRepository

    for copy in run.copies:
        _store_svg(course_id, copy)
    content = dict(question.content or {})
    program = content.pop("program")
    question = question.model_copy(update={"content": content})
    row = GenerationService._row_from_question(question)
    row.style_id = spec.style_id
    row.round_id = round_id
    row.target_subtopic_id = spec.target_subtopic_id
    row.figure_program = program
    row = QuestionRepository(session).add(row)
    report = question.validation_report
    if report is not None:
        row.validation_report = report.model_copy(update={"question_id": row.id})
        row.status = report.resulting_status()
    variants = [
        QuestionVariantRow(
            question_id=row.id,
            course_id=course_id,
            seed=copy.seed,
            ordinal=ordinal,
            content=copy.content,
            prompt=copy.prompt,
            reference_solution=copy.reference_solution,
        )
        for ordinal, copy in enumerate(run.copies)
    ]
    session.add_all(variants)
    session.flush()
    return ProgrammaticQuestionResult(row=row, attempts=attempts, variants=variants)


# --- regenerating one copy -------------------------------------------------------------------


def _blueprint_copy(
    row: QuestionRow, seed: int, course_id: int, executor: Executor, settings: Settings
) -> ProgramCopy:
    blueprint = _programmatic_blueprint(row)
    run = run_blueprint_program(
        row.figure_program or "",
        seeds=[seed],
        blueprint=blueprint,
        taxonomy={"topic_id": row.topic_id, "subtopic_ids": list(row.subtopic_ids)},
        course_id=course_id,
        executor=executor,
        limits=limits_from_settings(settings),
        modules=allowed_modules(settings),
    )
    if not run.ok:
        raise DomainRuleError(
            "The program could not make a new copy.", detail=" ".join(run.problems)
        )
    return run.copies[0]


def _programmatic_blueprint(row: QuestionRow) -> QuestionBlueprint:
    """The programmatic blueprint of ``row``, or a refusal."""
    try:
        blueprint = get_blueprint(row.blueprint_id or "")
    except KeyError:
        blueprint = None
    if blueprint is None or blueprint.mode != "programmatic":
        raise DomainRuleError(
            "Only a programmatic question has copies to regenerate.",
            detail=f"Question {row.id} has blueprint {row.blueprint_id!r}.",
        )
    return blueprint


def regenerate_copy(
    session: Session,
    question_id: int,
    ordinal: int,
    *,
    executor: Executor | None = None,
    validator: QuestionValidator | None = None,
) -> QuestionVariantRow:
    """Replace one copy of a program-written question with its program run for a new seed.

    Any programmatic blueprint (and a legacy computed-figure question). No model call: the
    stored program runs once more, for a seed none of the copies has used, and the new copy
    passes the same checks as at generation (the draft model, then the deterministic
    validator) and must differ from every other copy. Updates the copy in place and flushes;
    the caller commits. Copy 0 is also the question's ``content``, so replacing it updates the
    question's prompt, key and content too.

    Raises:
        NotFoundError: the question, or its copy ``ordinal``, does not exist.
        DomainRuleError: the question has no program; a student has already been served this
            copy (what they were scored against is kept); or the new copy fails its checks
            (``detail`` lists why).
        graders.ExecutorError: the executor could not run programs at all.
    """
    from app.persistence.models import StudentAttemptRow
    from app.validation import get_question_validator

    row = session.get(QuestionRow, question_id)
    if row is None:
        raise NotFoundError("Question not found.", detail=f"No question {question_id}.")
    if not row.figure_program or (row.blueprint_id is None and row.question_type is None):
        raise DomainRuleError(
            "Only a program-written question has copies to regenerate.",
            detail=f"Question {question_id} has no program.",
        )
    variants = list(
        session.scalars(
            select(QuestionVariantRow)
            .where(QuestionVariantRow.question_id == question_id)
            .order_by(QuestionVariantRow.ordinal)
        )
    )
    variant = next((v for v in variants if v.ordinal == ordinal), None)
    if variant is None:
        raise NotFoundError(
            "Copy not found.", detail=f"Question {question_id} has no copy {ordinal}."
        )
    served = session.scalar(
        select(StudentAttemptRow.id).where(StudentAttemptRow.variant_id == variant.id).limit(1)
    )
    if served is not None:
        raise DomainRuleError(
            "A student has already answered this copy, so it is kept.",
            detail=f"Copy {ordinal} of question {question_id} was served in attempt {served}.",
        )
    settings = get_settings()
    seed = max(v.seed for v in variants) + 1
    runner = executor or get_executor()
    copy: Any
    if row.blueprint_id is None:
        from app.generation.computed import legacy_copy

        copy = legacy_copy(row, seed, variant.course_id, runner, settings)
    else:
        copy = _blueprint_copy(row, seed, variant.course_id, runner, settings)
    if any(other.content == copy.content for other in variants if other is not variant):
        raise DomainRuleError(
            "The new copy is the same as another copy.",
            detail=f"Seed {seed} reproduced an existing copy of question {question_id}.",
        )
    question = Question.model_validate(row).model_copy(
        update={
            "prompt": copy.prompt,
            "reference_solution": copy.reference_solution,
            "tests": copy.tests,
            "content": {**(row.content or {}), **copy.content},
        }
    )
    failed = [
        check
        for check in (validator or get_question_validator(session)).validate(question).checks
        if not check.passed
    ]
    if failed:
        raise DomainRuleError(
            "The new copy fails its checks.",
            detail="; ".join(
                f"{check.detail or check.name}: {check.evidence}"
                if check.evidence
                else (check.detail or check.name)
                for check in failed
            ),
        )
    if isinstance(copy, ProgramCopy):
        _store_svg(variant.course_id, copy)
    variant.seed = seed
    variant.content = copy.content
    variant.prompt = copy.prompt
    variant.reference_solution = copy.reference_solution
    if ordinal == 0:
        row.prompt = copy.prompt
        row.reference_solution = copy.reference_solution
        row.tests = copy.tests
        row.content = question.content
    session.flush()
    return variant


__all__ = [
    "DISTINCT_CHECK",
    "MAX_PROGRAM_ATTEMPTS",
    "PROGRAM_CHECK",
    "STDLIB_MODULES",
    "ComputedProgramDraft",
    "ProgramCopy",
    "ProgramDraft",
    "ProgrammaticQuestionResult",
    "ProgrammaticRun",
    "allowed_modules",
    "check_program_copy",
    "copy_seeds",
    "distinct_check",
    "generate_programmatic_question",
    "limits_from_settings",
    "printed_schema",
    "program_instructions",
    "regenerate_copy",
    "run_blueprint_program",
]
