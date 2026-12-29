"""Code completion: finish the given code; scored by its tests (``code.python.tests``)."""

from __future__ import annotations

import ast
import io
import re
import tokenize
from dataclasses import replace
from functools import partial

from app.assessment.specs import GradingPlan
from app.domain.enums import QuestionType
from app.domain.questions import QuestionCheck
from app.generation.schemas import CodeCompletionDraft
from app.question_types._executable import Executable
from app.question_types._shared import EXECUTABLE_CONTRACT, parses
from app.validation.report import make_check
from app.validation.runner import LocalCodeRunner


class CodeCompletion(Executable):
    question_type = QuestionType.CODE_COMPLETION
    draft_model = CodeCompletionDraft
    instruction = (
        "Provide incomplete code to finish, a complete reference_solution, "
        "and executable test cases." + EXECUTABLE_CONTRACT
    )

    def grading_plan(self, content: dict, tests: object) -> GradingPlan:
        """The tests, behind one rule of its own: the answer keeps the starter code."""
        plan = super().grading_plan(content, tests)
        stub = content.get("code")
        if not isinstance(stub, str) or not stub.strip():
            return plan
        return replace(plan, check_answer=partial(starter_problem, stub))

    def authoring_checks(self, content: dict, runner: LocalCodeRunner) -> list[QuestionCheck]:
        """Usable tests and "the reference passes them" are ``gradable``'s (check_spec).

        A reference is still required here: grading a student does not need one, so
        ``check_spec`` cannot tell a missing reference from a question that has none.
        """
        del runner
        reference = content.get("reference_solution")
        stub = content.get("code")
        incomplete = (
            isinstance(stub, str)
            and bool(_BLANK_MARKER.search(stub))
            and not (isinstance(reference, str) and _same_code(stub, reference))
        )
        keeps_starter = (
            starter_problem(stub, reference)
            if isinstance(stub, str) and isinstance(reference, str)
            else None
        )
        return [
            make_check(
                "completion_reference_keeps_starter",
                keeps_starter is None,
                "Reference solution keeps the starter code",
                evidence=keeps_starter,
            ),
            make_check(
                "completion_reference_parses",
                isinstance(reference, str) and parses(reference),
                "Reference solution parses",
            ),
            make_check(
                "completion_stub_incomplete",
                incomplete,
                "Starter code leaves something to complete",
                evidence=None
                if incomplete
                else (
                    "The starter code in `code` must not be the reference solution: leave a "
                    "visible blank for the student (___, ..., pass, or a # TODO line)."
                ),
            ),
        ]


#: A stand-in for the part to write (``____``, ``__``, ``__BLANK__``); the code around it on the
#: line must stay.
_BLANK_TOKEN = re.compile(r"_{2,}(?:[A-Z]+_{2,})?")
#: A whole line that only stands in for code to write, so it may be replaced or removed.
_PLACEHOLDER_LINES = frozenset({"pass", "...", "…"})
#: A comment that points at the next line as the one to change (``# TODO: ...``).
_TODO_COMMENT = re.compile(
    r"#\s*(?i:todo|fixme|your code|fill|complete|write|implement|add|replace|make)"
)


#: Python 3.12+ splits an f-string into these tokens; older versions emit one STRING.
_FSTRING_TOKENS = frozenset(
    getattr(tokenize, name)
    for name in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
    if hasattr(tokenize, name)
)


def _lines_by_row(source: str) -> dict[int, tuple[list[str], str | None]] | None:
    """Each physical line's code tokens (comments dropped) and its comment, by line number.

    A string literal becomes ``STRING``: what a string says is the student's to edit (a blank
    can sit inside one), so only the code around it is compared.
    ``None`` if ``source`` cannot be tokenized (an unclosed bracket or string).
    """
    rows: dict[int, tuple[list[str], str | None]] = {}
    skip = {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type in skip:
                continue
            code, comment = rows.get(token.start[0], ([], None))
            if token.type == tokenize.COMMENT:
                comment = token.string
            elif token.type == tokenize.STRING or token.type in _FSTRING_TOKENS:
                if not (code and code[-1] == "STRING"):
                    code = [*code, "STRING"]
            else:
                code = [*code, token.string]
            rows[token.start[0]] = (code, comment)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None
    return rows


def _required_lines(stub: str) -> list[tuple[re.Pattern[str], str]]:
    """The starter's lines the answer must keep, in order: a pattern and the line as shown.

    Comments, placeholder lines (``pass``) and the line right after a ``# TODO`` comment may
    change. On a line with ``____`` only the blank is free: the code around it must stay.
    """
    rows = _lines_by_row(stub)
    if rows is None:
        return []
    shown = stub.splitlines()
    required: list[tuple[re.Pattern[str], str]] = []
    for row, (code, _comment) in sorted(rows.items()):
        if not code or " ".join(code) in _PLACEHOLDER_LINES:
            continue
        if _comment and _TODO_COMMENT.match(_comment):
            continue  # ``pattern = r''  # complete the pattern``: the line marks itself
        previous = rows.get(row - 1)
        if previous and not previous[0] and previous[1] and _TODO_COMMENT.match(previous[1]):
            continue
        pattern = " ".join(".+" if _BLANK_TOKEN.fullmatch(t) else re.escape(t) for t in code)
        required.append((re.compile(f"^{pattern}$"), shown[row - 1].strip()))
    return required


def starter_problem(stub: str, answer: str) -> str | None:
    """Why ``answer`` does not keep the starter code ``stub``, or ``None`` if it does.

    Every kept starter line must appear in the answer in order, ignoring spacing and comments,
    so a student cannot delete the given code and print the expected output instead.
    """
    required = _required_lines(stub)
    rows = _lines_by_row(answer)
    if not required or rows is None:
        # Unreadable code is left to the tests, which fail it with the real error.
        return None
    written = iter(" ".join(code) for _row, (code, _c) in sorted(rows.items()) if code)
    for pattern, line in required:
        if not any(pattern.match(candidate) for candidate in written):
            return (
                "Keep the starter code and only fill in the blanks (____). "
                f"This line from the starter code is missing or was changed:\n    {line}"
            )
    return None


#: What marks the part the student completes. Lenient on purpose: any of these counts.
_BLANK_MARKER = re.compile(
    r"_{3,}|\.\.\.|…|\bpass\b|NotImplementedError"
    r"|#\s*(?i:todo|fixme|your code|fill|complete|write|implement|add|replace)",
)


def _same_code(stub: str, reference: str) -> bool:
    """Equal ignoring whitespace and comments (by AST when both parse, else by text)."""
    try:
        return ast.dump(ast.parse(stub)) == ast.dump(ast.parse(reference))
    except (SyntaxError, ValueError):
        return " ".join(stub.split()) == " ".join(reference.split())


TYPE = CodeCompletion()
