"""Ordering: put the blocks in order; graded by ``structured.ordering``.

``allow_indent`` (a blueprint option) decides the variant:

- ``False``: steps of a procedure in order. Blocks carry no indent; the grader ignores indents.
- ``True``: a code puzzle (Parsons). Each block has an indent level the student must also set;
  with ``code_language == "python"`` the reconstructed solution must compile.

Ported from ``app.question_types.parsons``. The answer convention is the grader's: one block id
per line (leading spaces give the indent, four per level), or one comma-separated line.
"""

from __future__ import annotations

import json
import random
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, Field

from app.assessment.specs import GradingPlan, Unmarkable
from app.domain.questions import QuestionCheck
from app.responses.base import DraftFields, ResponseView, explanation, make_check, same


class OrderingBlock(BaseModel):
    """One block: an id and the text the student reads."""

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class IndentedBlock(OrderingBlock):
    """A code block: also its indent level in the solution."""

    indent: int = Field(ge=0)


def allows_indent(options: Mapping[str, Any]) -> bool:
    return options.get("allow_indent") is True


def _valid_indent(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def reference_source(blocks: list[dict], order_ids: list[str]) -> str | None:
    """The solution text, or ``None`` when a block in the order lacks text or an indent."""
    by_id = {str(block.get("id")): block for block in blocks if isinstance(block, dict)}
    lines = []
    for block_id in order_ids:
        block = by_id.get(block_id)
        text = block.get("text") if block is not None else None
        indent = block.get("indent") if block is not None else None
        if not isinstance(text, str) or not _valid_indent(indent):
            return None
        lines.append(" " * (4 * indent) + text)
    return "\n".join(lines) if lines else None


class Ordering:
    kind = "ordering"
    capability = "structured.ordering"

    def draft_fields(self, options: Mapping[str, Any]) -> DraftFields:
        block = IndentedBlock if allows_indent(options) else OrderingBlock
        return {
            "blocks": (list[block], Field(min_length=2)),
            "correct_order": (
                list[str],
                Field(min_length=2, description="Every block id, once each, in solution order."),
            ),
        }

    def draft_problems(self, draft: Any, options: Mapping[str, Any]) -> list[str]:
        del options
        block_ids = {block.id for block in draft.blocks}
        unknown = [block_id for block_id in draft.correct_order if block_id not in block_ids]
        if unknown:
            return [f"correct_order references unknown block ids: {', '.join(unknown)}"]
        return []

    def reference_answer(self, content: dict) -> str | None:
        order = content.get("correct_order")
        blocks = content.get("blocks")
        if not isinstance(order, list) or not isinstance(blocks, list):
            return None
        indents = {
            str(block.get("id")): block.get("indent", 0)
            for block in blocks
            if isinstance(block, dict)
        }
        return json.dumps({"correct_order": order, "indents": indents})

    def grading_plan(
        self, content: dict, tests: object, options: Mapping[str, Any]
    ) -> GradingPlan:
        del tests
        indented = allows_indent(options)
        correct_order = content.get("correct_order")
        if not isinstance(correct_order, list) or not correct_order:
            raise Unmarkable("no correct block order is recorded")
        blocks = content.get("blocks")
        if not isinstance(blocks, list) or not blocks:
            raise Unmarkable("no blocks are recorded")
        by_id = {
            str(block.get("id")): block
            for block in blocks
            if isinstance(block, dict) and block.get("id") is not None
        }
        spec_blocks = []
        for block_id in correct_order:
            block = by_id.get(str(block_id))
            if block is None:
                raise Unmarkable(f"block {block_id!r} is not recorded")
            indent = block.get("indent") if indented else 0
            if not _valid_indent(indent):
                raise Unmarkable(f"block {block_id!r} has no valid indentation recorded")
            spec_blocks.append({"id": str(block_id), "indent": indent})
        spec = {
            "blocks": spec_blocks,
            "correct_order": [str(block_id) for block_id in correct_order],
            "check_indent": indented,
            "explanation": explanation(content),
        }
        return GradingPlan(self.capability, spec, same)

    def authoring_checks(self, content: dict, options: Mapping[str, Any]) -> list[QuestionCheck]:
        """Unknown ids in the order and bad indents are ``gradable``'s.

        Every block must be used exactly once (the grader would accept unused blocks as
        distractors, which this response does not author); a code puzzle must also compile.
        """
        blocks = content.get("blocks")
        order = content.get("correct_order")
        valid_blocks = (
            isinstance(blocks, list)
            and bool(blocks)
            and all(isinstance(block, dict) for block in blocks)
        )
        block_ids = [str(block.get("id")) for block in blocks] if valid_blocks else []
        order_ids = [str(block_id) for block_id in order] if isinstance(order, list) else []
        all_blocks_used = (
            valid_blocks
            and len(set(block_ids)) == len(block_ids)
            and sorted(order_ids) == sorted(block_ids)
        )
        checks = [
            make_check(
                "ordering_uses_every_block_once",
                all_blocks_used,
                "Canonical order uses every block once",
            )
        ]
        if allows_indent(options) and options.get("code_language") == "python":
            compiles, evidence = False, None
            source = reference_source(blocks, order_ids) if valid_blocks else None
            if source is not None:
                try:
                    compile(source, "<ordering>", "exec")
                except (SyntaxError, TypeError, ValueError) as error:
                    evidence = str(error)
                else:
                    compiles = True
            checks.append(
                make_check(
                    "ordering_reference_compiles",
                    compiles,
                    "Reconstructed solution compiles",
                    evidence,
                )
            )
        return checks

    def student_view(
        self, content: dict, *, seed: int, options: Mapping[str, Any]
    ) -> ResponseView:
        """Blocks, shuffled, all at indent 0.

        Stored order is the correct order, so publishing it unshuffled would answer the
        puzzle; stored indents are part of the answer too, so they are never published. The
        shuffle is seeded (on the attempt id) so a reload shows the same arrangement.
        """
        blocks = content.get("blocks")
        indented = allows_indent(options)
        if not isinstance(blocks, list):
            return ResponseView(allow_indent=indented)
        presentable = [
            # Leading spaces in the text would give the stored indent away; the indent control
            # sets it instead.
            {"id": str(block.get("id")), "text": str(block.get("text")).lstrip(), "indent": 0}
            for block in blocks
            if isinstance(block, dict)
            and block.get("id") is not None
            and block.get("text") is not None
        ]
        random.Random(seed).shuffle(presentable)
        return ResponseView(blocks=presentable, allow_indent=indented)


RESPONSE = Ordering()
