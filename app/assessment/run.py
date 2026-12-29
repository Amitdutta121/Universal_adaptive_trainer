"""Run a student's Python before they submit: the program's output only, never graded or stored.

One service function for the quiz link and the adaptive classroom, on the same executor and
time limit as grading, so "Run" and "Check answer" see the same program behaviour.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.assessment.serving import StudentPayload
from app.config import get_settings
from app.errors import CodeExecutionUnavailableError, DomainRuleError
from graders import ExecutorError, get_executor
from graders.python import run_python

#: Per-stream cap on what is sent back; a print loop must not flood the page.
OUTPUT_LIMIT = 10_000


class RunCodeRequest(BaseModel):
    code: str = Field(max_length=20_000)
    stdin: str = Field(default="", max_length=10_000)


class RunCodeOut(BaseModel):
    stdout: str
    stderr: str
    #: ``None`` when the program did not finish (timed out or killed).
    exit_code: int | None
    timed_out: bool
    truncated: bool = False


def is_runnable(view: StudentPayload) -> bool:
    """Only Python code-editor questions can be run."""
    return view.response_type == "code_editor" and view.code_language == "python"


def run_student_code(view: StudentPayload, code: str, stdin: str = "") -> RunCodeOut:
    """Run ``code`` for the question ``view`` describes and return what it printed.

    Raises:
        DomainRuleError: the question is not a Python code question.
        CodeExecutionUnavailableError: the executor could not run code at all.
    """
    if not is_runnable(view):
        raise DomainRuleError("Only Python code questions can be run.")
    try:
        result = run_python(get_executor(), code, stdin, get_settings().validation_timeout_seconds)
    except ExecutorError as error:
        raise CodeExecutionUnavailableError(
            "Code could not be run right now.", detail=str(error)
        ) from error
    truncated = len(result.stdout) > OUTPUT_LIMIT or len(result.stderr) > OUTPUT_LIMIT
    return RunCodeOut(
        stdout=result.stdout[:OUTPUT_LIMIT],
        stderr=result.stderr[:OUTPUT_LIMIT],
        exit_code=result.exit_code,
        timed_out=result.timed_out,
        truncated=truncated,
    )
