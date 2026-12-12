"""Code editor: the student writes a program; scored by its tests (``code.python.tests``).

The draft carries ``reference_solution`` and hidden ``tests``. The editor's starting text is the
blueprint's ``code`` stimulus when it has one (completion, debugging: the stimulus *is* the
starter), otherwise the optional ``starter_code`` field (writing from scratch).

Each test is run as in ``graders.python``: the solution is executed as a whole program, the
test's ``assert`` code is appended after it, ``stdin`` is piped in, and the test passes on a
clean exit with matching ``stdout`` when one is set.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from typing import Any

from pydantic import Field, ValidationError

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, make_check, present_text, same
from graders.python import PythonTestCase

#: What marks the part the student completes. Lenient on purpose: any of these counts.
BLANK_MARKER = re.compile(
    r"_{3,}|\.\.\.|…|\bpass\b|NotImplementedError"
    r"|#\s*(?i:todo|fixme|your code|fill|complete|write|implement|add|replace)",
)


def parses(source: object) -> bool:
    if not isinstance(source, str):
        return False
    try:
        ast.parse(source)
    except (SyntaxError, TypeError, ValueError):
        return False
    return True


def same_code(left: str, right: str) -> bool:
    """Equal ignoring whitespace and comments (by AST when both parse, else by text)."""
    try:
        return ast.dump(ast.parse(left)) == ast.dump(ast.parse(right))
    except (SyntaxError, ValueError):
        return " ".join(left.split()) == " ".join(right.split())


def parse_tests(raw: object) -> list[PythonTestCase] | None:
    """Stored test cases, or ``None`` when absent, empty or not shaped like cases."""
    if not isinstance(raw, list) or not raw:
        return None
    try:
        return [PythonTestCase.model_validate(case) for case in raw]
    except (ValidationError, TypeError):
        return None


def _starts_from_stimulus(options: Mapping[str, Any]) -> bool:
    return options.get("stimulus") == "code"


def starter_code(content: dict, options: Mapping[str, Any]) -> str | None:
    if _starts_from_stimulus(options):
        stimulus = content.get("stimulus")
        source = stimulus.get("source") if isinstance(stimulus, dict) else None
    else:
        source = content.get("starter_code")
    return source if isinstance(source, str) else None


class CodeEditor:
    kind = "code_editor"
    capability = "code.python.tests"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        fields: DraftFields = {
            "reference_solution": (
                str,
                Field(min_length=1, description="The complete correct program, runnable as-is."),
            ),
            "tests": (list[PythonTestCase], Field(min_length=1)),
        }
        if not _starts_from_stimulus(options):
            fields["starter_code"] = (
                str | None,
                Field(default=None, description="Optional code the editor starts with."),
            )
        return fields

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del draft, options
        return []

    def reference_answer(self, content: dict) -> str | None:
        reference = content.get("reference_solution")
        return reference if isinstance(reference, str) else None

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del options
        cases = parse_tests(content.get("tests")) or parse_tests(tests)
        if not cases:
            raise Unmarkable("no usable test cases are stored")
        from app.config import get_settings

        spec: dict[str, Any] = {
            "tests": [case.model_dump(by_alias=True) for case in cases],
            "timeout_s": get_settings().validation_timeout_seconds,
        }
        reference = content.get("reference_solution")
        if isinstance(reference, str):
            # Grading a student ignores it; ``check_spec`` runs it to prove the tests are passable.
            spec["reference_solution"] = reference
        return GradingPlan(self.capability, spec, same)

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """Usable tests and "the reference passes them" are ``gradable``'s (check_spec).

        A reference is still required here: grading a student does not need one, so
        ``check_spec`` cannot tell a missing reference from a question that has none.
        """
        reference = content.get("reference_solution")
        checks = [
            make_check(
                "code_reference_parses",
                present_text(reference) and parses(reference),
                "Reference solution parses",
            ),
            make_check(
                "code_tests_usable",
                parse_tests(content.get("tests")) is not None,
                "Test cases are usable",
            ),
        ]
        if not _starts_from_stimulus(options):
            # The starter is published to the student; it must not be the answer.
            starter = content.get("starter_code")
            leaks = (
                present_text(starter)
                and isinstance(reference, str)
                and same_code(starter, reference)
            )
            checks.append(
                make_check(
                    "code_starter_not_reference",
                    not leaks,
                    "Starter code is not the reference solution",
                    "The starter code is the reference solution." if leaks else None,
                )
            )
        return checks

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed
        return ResponseView(
            starter_code=starter_code(content, options),
            code_language=str(options.get("code_language", "python")),
        )


RESPONSE = CodeEditor()
