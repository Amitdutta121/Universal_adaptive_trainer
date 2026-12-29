"""Request and response shapes for quizzes, shared by the routes and the agent's tools."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.domain.enums import Difficulty, QuestionType
from app.responses.base import ResponseKind
from app.stimuli.schema import Stimulus

QuizStatus = Literal["draft", "published"]

FENCE = "```"


def tidy_fences(text: str) -> str:
    """Put text written right after a closing code fence on its own line.

    Models often write ``"```python\\nx = 1\\n```What is printed?"``; Markdown then never closes
    the block and the question renders inside the code. An opening fence keeps its language tag.
    """
    lines: list[str] = []
    inside = False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith(FENCE):
            if inside and stripped != FENCE:
                lines.extend([FENCE, stripped[len(FENCE) :].strip()])
                inside = False
                continue
            inside = not inside
        lines.append(line)
    return "\n".join(lines)


class QuizQuestionIn(BaseModel):
    """One question under one subtopic of the quiz's syllabus: of a registered ``direct``
    blueprint (ADR-086) or of a built legacy question type. Exactly one of the two is named.

    ``content`` is that blueprint's (or type's) draft without the taxonomy claim: the same
    fields a bank question of it stores (``prompt``, ``explanation``, the ``stimulus`` when the
    blueprint has one, and the response's answer fields, e.g. ``options`` +
    ``correct_option_index``). A blueprint question is validated against the blueprint's
    composed draft model and its deterministic stages 2-4 (stimulus, response + gradable,
    cross-checks) when saved; a legacy one against its type's schema and authoring checks.
    """

    subtopic_id: int
    question_type: QuestionType | None = None
    blueprint_id: str | None = Field(default=None, max_length=64)
    content: dict[str, Any]
    #: The level the question is pitched at (ADR-093); leave empty on a non-levelled quiz.
    difficulty: Difficulty | None = None

    @model_validator(mode="after")
    def _one_format(self) -> QuizQuestionIn:
        if (self.question_type is None) == (self.blueprint_id is None):
            raise ValueError("Name exactly one of blueprint_id or question_type.")
        return self


#: A professor's edit replaces the whole question, so it is validated exactly like a new one.
QuizQuestionUpdate = QuizQuestionIn


class CreateQuizRequest(BaseModel):
    curriculum_version_id: int
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    questions: list[QuizQuestionIn] = Field(default_factory=list)


class UpdateQuizRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class AddQuizQuestionsRequest(BaseModel):
    questions: list[QuizQuestionIn] = Field(min_length=1)


class QuizQuestionOut(BaseModel):
    """A question as the professor edits it: its type and full content, answer key included."""

    id: int
    subtopic_id: int
    position: int
    question_type: QuestionType
    #: The blueprint (ADR-086); ``None`` for a legacy question type.
    blueprint_id: str | None = None
    prompt: str
    content: dict[str, Any]
    explanation: str
    difficulty: Difficulty | None = None


class QuizSummaryOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: QuizStatus
    curriculum_version_id: int
    curriculum_label: str
    question_count: int
    subtopic_count: int
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None


class QuizListOut(BaseModel):
    quizzes: list[QuizSummaryOut]


class QuizSubtopicOut(BaseModel):
    id: int
    name: str
    description: str | None
    question_count: int
    #: Questions per level (ADR-093); empty when the quiz is not levelled.
    difficulty_counts: dict[Difficulty, int] = Field(default_factory=dict)


class QuizTopicOut(BaseModel):
    id: int
    name: str
    description: str | None
    #: Questions under all of the topic's subtopics: what a student answers on Learn.
    question_count: int
    subtopics: list[QuizSubtopicOut]


class QuizDetailOut(QuizSummaryOut):
    """The quiz with its syllabus tree and every question, answer key included (professor)."""

    topics: list[QuizTopicOut]
    questions: list[QuizQuestionOut]


# -- Student side: no answer key until the student has answered ------------------------------


class StudentQuizCardOut(BaseModel):
    id: int
    title: str
    description: str | None
    question_count: int
    topic_count: int


class StudentQuizListOut(BaseModel):
    course_name: str
    quizzes: list[StudentQuizCardOut]


class StudentQuizOut(BaseModel):
    id: int
    title: str
    description: str | None
    course_id: int
    course_name: str
    question_count: int
    topics: list[QuizTopicOut]
    #: The quiz's questions carry difficulties, so the student picks a level (ADR-093).
    levelled: bool = False


class StudentQuizQuestionOut(BaseModel):
    """What a student sees before answering: the shared student whitelist
    (:func:`app.assessment.serving.student_payload`), the same fields the adaptive classroom
    serves. No answer field, ever."""

    id: int
    question_type: QuestionType
    #: The blueprint (ADR-086); ``None`` for a legacy question type.
    blueprint_id: str | None = None
    #: How the student answers: the widget to show.
    response_type: ResponseKind | None = None
    prompt: str
    #: What the student reads alongside the prompt; ``None`` when there is none.
    stimulus: Stimulus | None = None
    options: list[str] | None = None
    #: Select-all: several options may be chosen (submitted as ``"0,2"``).
    multi_select: bool = False
    #: Legacy types only: the code to reason about.
    code: str | None = None
    blocks: list[dict[str, Any]] | None = None
    #: Ordering only: whether the student sets each block's indent.
    allow_indent: bool = True
    #: Code editor only: what the editor starts with, and its language.
    starter_code: str | None = None
    code_language: str | None = None
    answer_hint: str | None = None
    #: Legacy types only: the figure (ADR-080).
    figure: dict[str, Any] | None = None
    takes_unit: bool | None = None
    difficulty: Difficulty | None = None
    subtopic_id: int | None = None


class StudentTopicQuizOut(BaseModel):
    """A topic's questions for Learn, every subtopic's together, without the answer key."""

    quiz_id: int
    quiz_title: str
    topic_id: int
    topic_name: str
    questions: list[StudentQuizQuestionOut]
    #: Levelled quizzes only (ADR-093): ``slots[i][level]`` is the question shown at slot ``i``
    #: when the student picks ``level``. ``questions`` then holds every question once.
    slots: list[dict[Difficulty, int]] = Field(default_factory=list)


class QuizAnswerRequest(BaseModel):
    """The student's answer in the form the adaptive classroom submits it for the type."""

    answer: str = Field(max_length=20_000)
    #: How long the question was on screen before this answer, as the page measured it. A study
    #: answer stores the moment it was shown from this, for time-per-question analysis.
    seconds_on_question: float | None = Field(default=None, ge=0, le=86_400)


class QuizAnswerOut(BaseModel):
    """The mark, by the type's own grader, and everything needed to review the answer.

    A study pre-test or post-test answer comes back unmarked (:meth:`withheld`, ADR-106).
    """

    #: ``None`` when the mark is withheld.
    score: float | None
    correct: bool | None
    passed_tests: int | None = None
    total_tests: int | None = None
    #: The grader's own feedback (failing tests, a format problem), when it has any.
    detail: str | None = None
    #: The static feedback every student gets.
    explanation: str
    #: The question's full content, answer key included, now that it has been answered.
    content: dict[str, Any]
    #: A study question the participant had already answered (ADR-091): this is the mark of
    #: that first answer, which stands, and ``recorded_answer`` is what they submitted then.
    already_answered: bool = False
    recorded_answer: str | None = None

    def withheld(self) -> QuizAnswerOut:
        """This response without the mark, the feedback or the answer key."""
        return QuizAnswerOut(
            score=None,
            correct=None,
            explanation="",
            content={},
            already_answered=self.already_answered,
            recorded_answer=self.recorded_answer,
        )
