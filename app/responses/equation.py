"""Equation: the student writes an expression or an equation; graded by
``symbolic.expression_equivalence``.

Ported from ``app.question_types.equation_response``. Whether ``expected`` parses, uses only
declared variables and is checkable numerically is the grader's ``check_spec`` (the generic
``gradable`` check); the checks here are only the ones that are not about grading.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from pydantic import Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, make_check, same, string_list

#: A variable name the grader accepts: a letter, then letters, digits or single underscores.
_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
#: Characters that make an expected answer more than a lone symbol or number.
_OPERATORS = frozenset("+-*/^()=")
_ASKED_FOR = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*=(?!=)(.*)$", re.DOTALL)


def _answer_side(variables: list[str]):
    """In expression mode, ``v_f = sqrt(2*g*h)`` is graded as ``sqrt(2*g*h)``.

    Only a single name that is not one of the declared variables is dropped, so ``2*y = 4*x``
    (a real equation) still reads as a format error rather than being silently half-graded.
    """
    declared = set(variables)

    def rewrite(answer: str) -> str:
        match = _ASKED_FOR.match(answer) if isinstance(answer, str) else None
        if match and match.group(1) not in declared and "=" not in match.group(2):
            return match.group(2)
        return answer

    return rewrite


def _compact(text: str) -> str:
    return "".join(text.split())


def _names(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} and {items[-1]}"


class Equation:
    kind = "equation"
    capability = "symbolic.expression_equivalence"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        del options
        return {
            "expected": (
                str,
                Field(
                    min_length=1,
                    description=(
                        "One correct answer in plain math syntax, e.g. 'n*(n-1)/2' or, in "
                        "equation mode, 'y = 2*x + 1'."
                    ),
                ),
            ),
            "variables": (
                list[str],
                Field(description="Every symbol the answer uses. Empty for a number."),
            ),
            "equation": (
                bool,
                Field(default=False, description="True when the answer is left = right."),
            ),
            "allowed_functions": (
                list[str] | None,
                Field(default=None, description="Restricts which functions an answer may use."),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        problems = []
        invalid = [n for n in draft.variables if not _VARIABLE.fullmatch(n) or "__" in n]
        if invalid:
            problems.append(f"variables must be plain names such as x or v_0, not {invalid}.")
        if len(set(draft.variables)) != len(draft.variables):
            problems.append("variables must not list a name twice.")
        signs = draft.expected.count("=")
        if draft.equation and signs != 1:
            problems.append("In equation mode, expected must contain exactly one '='.")
        if not draft.equation and signs:
            problems.append("expected contains '='; set equation to true or give an expression.")
        if draft.allowed_functions is not None:
            from graders.symbolic import SAFE_NAMES

            unknown = [name for name in draft.allowed_functions if name not in SAFE_NAMES]
            if unknown:
                problems.append(
                    f"allowed_functions may only name {sorted(SAFE_NAMES)}, not {unknown}."
                )
        return problems

    def reference_answer(self, content: dict) -> str | None:
        expected = content.get("expected")
        return expected if isinstance(expected, str) else None

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests, options
        expected = content.get("expected")
        if not isinstance(expected, str) or not expected.strip():
            raise Unmarkable("no expected expression is recorded")
        variables = string_list(content.get("variables", []))
        if variables is None:
            raise Unmarkable("the variables are not a list of names")
        spec: dict[str, object] = {
            "expected": expected,
            "variables": variables,
            "equation": content.get("equation") is True,
            "explanation": explanation(content),
        }
        allowed = content.get("allowed_functions")
        if allowed is not None:
            functions = string_list(allowed)
            if functions is None:
                raise Unmarkable("the allowed functions are not a list of names")
            spec["allowed_functions"] = functions
        rewrite = same if spec["equation"] else _answer_side(variables)
        return GradingPlan(self.capability, spec, rewrite)

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        del options
        expected = content.get("expected")
        prompt = content.get("prompt")
        compact_expected = _compact(expected) if isinstance(expected, str) else ""
        # A lone symbol is bound to appear in its own question, so only an answer with an
        # operator in it can be said to be given away.
        leaked = (
            bool(compact_expected)
            and bool(_OPERATORS & set(compact_expected))
            and isinstance(prompt, str)
            and compact_expected in _compact(prompt)
        )
        return [
            make_check(
                "equation_answer_not_in_prompt",
                not leaked,
                "Prompt does not state the answer",
                f"The prompt contains the expected answer {expected!r}." if leaked else None,
            ),
        ]

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed, options
        variables = string_list(content.get("variables")) or []
        what = "an equation, left = right," if content.get("equation") is True else "an expression"
        using = f" using {_names(variables)}" if variables else ""
        parts = [
            f"Write {what}{using}.",
            "Use ^ for powers (x^2) and * for multiplication; 2x also means 2*x.",
        ]
        allowed = string_list(content.get("allowed_functions"))
        if allowed is not None:
            names = [name for name in allowed if name not in ("pi", "E")]
            parts.append(
                f"Functions you may use: {', '.join(names)}." if names else "Use no functions."
            )
        return ResponseView(answer_hint=" ".join(parts))


RESPONSE = Equation()
