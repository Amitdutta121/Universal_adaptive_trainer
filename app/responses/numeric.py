"""Numeric: one number, with a unit when the quantity has one; graded by ``quantity.units``.

Ported from ``app.question_types.numeric_response`` without the optional ``answer_check``
(ADR-086: no soft-passing escape hatch). ``calculation`` is required: the key is recomputed
from it, never trusted. The student answers number first and unit after (``"9.81 m/s^2"``),
which is the grader's own convention, so the answer passes through unchanged.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any

from pydantic import Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses._arithmetic import evaluate_arithmetic
from app.responses.base import DraftFields, ResponseView, explanation, make_check, number, same

#: Unit strings that mean "a pure number"; the grader then accepts a bare number.
_DIMENSIONLESS = frozenset({"", "1", "dimensionless"})

#: Decimal numbers as a prompt would write them: 9.81, -3, .5, 1.2e3.
_PROMPT_NUMBER = re.compile(r"(?<![\w.])[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")

#: How far the recorded value may sit from its own calculation, as a share of the answer's
#: tolerance: a key off by more than a fifth of the tolerance would mark right answers wrong.
_KEY_SHARE_OF_TOLERANCE = 0.2


def format_number(value: float) -> str:
    """Shortest exact text for a stored value: 9.81, 20, 6.02e+23."""
    return f"{int(value)}" if value.is_integer() and abs(value) < 1e15 else repr(value)


def _is_dimensionless(unit: str) -> bool:
    return unit.strip().casefold() in _DIMENSIONLESS


def calculation_check(content: dict) -> QuestionCheck:
    """The answer key equals its own stated calculation (catches a mis-rounded or wrong key)."""
    name, detail = "numeric_value_matches_calculation", "The answer matches its calculation"
    value = number(content.get("value"))
    calculation = content.get("calculation")
    if not isinstance(calculation, str) or not calculation.strip():
        return make_check(name, False, detail, "No calculation is recorded.")
    try:
        computed = evaluate_arithmetic(calculation)
    except ValueError as error:
        return make_check(name, False, detail, f"calculation {calculation!r}: {error}")
    if value is None:
        return make_check(name, False, detail, "No numeric value is recorded.")
    relative = number(content.get("relative_tolerance")) or 0.0
    absolute = number(content.get("absolute_tolerance")) or 0.0
    allowed = _KEY_SHARE_OF_TOLERANCE * max(relative * abs(computed), absolute)
    if abs(value - computed) <= max(allowed, 1e-12 * max(1.0, abs(computed))):
        return make_check(name, True, detail)
    return make_check(
        name,
        False,
        detail,
        f"value is {format_number(value)} but calculation {calculation} gives {computed:.6g}; "
        "set value to the calculation's result.",
    )


def states_value(prompt: str, value: float) -> bool:
    """Whether the prompt writes the answer's number itself (the same number, not a near one)."""
    for match in _PROMPT_NUMBER.finditer(prompt):
        try:
            found = float(match.group())
        except ValueError:
            continue
        if math.isclose(found, value, rel_tol=1e-9, abs_tol=0.0):
            return True
    return False


class Numeric:
    kind = "numeric"
    capability = "quantity.units"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        del options
        return {
            "value": (
                float,
                Field(allow_inf_nan=False, description="The correct answer's number, in `unit`."),
            ),
            "unit": (
                str,
                Field(
                    description=(
                        'The answer\'s unit as a standard ASCII symbol, e.g. "ms", "KiB", "m/s". '
                        'Use "" when the answer is a pure number (a count, a ratio).'
                    )
                ),
            ),
            "relative_tolerance": (
                float | None,
                Field(
                    default=0.01,
                    ge=0,
                    allow_inf_nan=False,
                    description="How close an answer must be, as a fraction of value.",
                ),
            ),
            "absolute_tolerance": (
                float | None,
                Field(
                    default=None,
                    ge=0,
                    allow_inf_nan=False,
                    description="How close an answer must be, in `unit`. Required when value is 0.",
                ),
            ),
            "accepted_units": (
                list[str] | None,
                Field(
                    default=None,
                    description="Only when the answer must be given in particular units.",
                ),
            ),
            "sig_figs": (
                int | None,
                Field(default=None, ge=1, description="Minimum significant figures, if assessed."),
            ),
            "calculation": (
                str,
                Field(
                    min_length=1,
                    description=(
                        "One arithmetic expression over the given numbers that computes value, "
                        "e.g. 0.3*4 + 0.7*10 or 2^10/8. Evaluated to check value."
                    ),
                ),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        problems = []
        relative = draft.relative_tolerance or 0.0
        absolute = draft.absolute_tolerance or 0.0
        if draft.value == 0 and absolute <= 0:
            problems.append("value is 0, so give an absolute_tolerance above 0.")
        elif relative <= 0 and absolute <= 0:
            problems.append("give a relative_tolerance or an absolute_tolerance above 0.")
        if draft.accepted_units is not None and not all(u.strip() for u in draft.accepted_units):
            problems.append("accepted_units, when given, must name units.")
        if draft.accepted_units == []:
            problems.append("accepted_units, when given, must name at least one unit.")
        return problems

    def reference_answer(self, content: dict) -> str | None:
        value = number(content.get("value"))
        unit = content.get("unit")
        if value is None:
            return None
        return f"{format_number(value)} {unit if isinstance(unit, str) else ''}".strip()

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests, options
        value = number(content.get("value"))
        if value is None:
            raise Unmarkable("no numeric value is recorded")
        unit = content.get("unit")
        if not isinstance(unit, str):
            raise Unmarkable("no unit is recorded")
        relative = number(content.get("relative_tolerance"))
        absolute = number(content.get("absolute_tolerance"))
        spec: dict[str, Any] = {
            "value": value,
            "unit": unit.strip(),
            "tolerance": (
                None
                if relative is None and absolute is None
                else {"relative": relative, "absolute": absolute}
            ),
            "accepted_units": content.get("accepted_units"),
            "sig_figs": content.get("sig_figs"),
            "explanation": explanation(content),
        }
        return GradingPlan(self.capability, spec, same)

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        del options
        value = number(content.get("value"))
        prompt = content.get("prompt")
        gives_away = value is not None and isinstance(prompt, str) and states_value(prompt, value)
        if value is None:
            evidence = "No numeric value is recorded; set value to the answer's number."
        elif gives_away:
            evidence = (
                f"The prompt contains the answer's number {format_number(value)}; "
                "ask for it instead of stating it."
            )
        else:
            evidence = None
        return [
            calculation_check(content),
            make_check(
                "numeric_value_not_in_prompt",
                value is not None and not gives_away,
                "The prompt does not state the answer",
                evidence,
            ),
        ]

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        del seed, options
        unit = content.get("unit")
        unit = unit.strip() if isinstance(unit, str) else ""
        accepted = content.get("accepted_units")
        if isinstance(accepted, list) and accepted and all(isinstance(u, str) for u in accepted):
            hint = f"Give a number with its unit, in {' or '.join(accepted)}."
            takes_unit = True
        elif _is_dimensionless(unit):
            hint = "Give a number."
            takes_unit = False
        else:
            hint = f"Give a number with its unit, e.g. in {unit}."
            takes_unit = True
        sig_figs = content.get("sig_figs")
        if isinstance(sig_figs, int) and not isinstance(sig_figs, bool) and sig_figs > 0:
            hint += f" Use at least {sig_figs} significant figures."
        return ResponseView(answer_hint=hint, takes_unit=takes_unit)


RESPONSE = Numeric()
