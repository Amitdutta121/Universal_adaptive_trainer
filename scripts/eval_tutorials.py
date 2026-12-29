"""Tutorial eval: from known book sections, does each recipe produce a valid block that says
what the sections say and none of the classic wrong beliefs?

**Spends API: the ``tutorials`` role's model, one call per attempt (retried on an invalid
block); the whole set is well under a dollar.** A stepper block is also loaded in a headless
browser (Playwright), as in production. Nothing touches ``data/adaptive_trainer.db``.

    python -m scripts.eval_tutorials
    python -m scripts.eval_tutorials --case range_misconception_worked

Cases live in ``tests/fixtures/tutorial_cases.yaml``: the shared eval course, and per case a
subtopic, a recipe, a guidance level and the ``sections`` to write from. Retrieval is pinned to
those sections, so the eval measures the writer, not the retriever (``eval_retrieval`` does
that). It runs :func:`app.tutorials.generator.generate_block` and checks the block with
:func:`check`. There is no groundedness judge in the product; ``mentions`` and ``excludes``
are the cheap deterministic stand-in: terms the sections teach, and statements they refute.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from scripts.eval_common import (
    FIXTURES,
    CountingClient,
    Course,
    fresh_database,
    load_cases,
    mentions,
    report,
    run_all,
    seed_course,
)

CASES = FIXTURES / "tutorial_cases.yaml"


class PinnedRetriever:
    """Returns the case's own sections as the subtopic's chunks, best first."""

    def __init__(self, chunk_ids: list[str]) -> None:
        self.chunk_ids = chunk_ids

    def for_subtopic(self, subtopic_id: int, *, top_k: int = 5, **_: Any) -> list[Any]:
        from app.retrieval.chunks import RetrievedChunk

        return [
            RetrievedChunk(chunk_id=c, book_id=0, book_title="", heading_path=[], page_start=None,
                           page_end=None, score=1.0, snippet="")
            for c in self.chunk_ids[:top_k]
        ]  # fmt: skip


def block_text(payload: dict[str, Any]) -> str:
    """Everything the student reads in a block, as one string (the html markup left out)."""
    return json.dumps({k: v for k, v in payload.items() if k != "html"}, ensure_ascii=False)


def check(block: dict[str, Any], expect: dict[str, Any]) -> list[str]:
    """Why a block fails ``expect``; empty when it passes.

    ``block`` keys: ``status``, ``error``, ``text`` (:func:`block_text`), ``attempts``.
    ``expect`` keys: ``mentions`` (each pattern appears), ``excludes`` (none appears),
    ``max_attempts`` (default 2: one retry is normal, more is a cost problem).
    """
    if block["status"] == "failed":
        return [f"block failed: {block['error']}"]
    problems = []
    for pattern in expect.get("mentions", []):
        if not mentions(block["text"], pattern):
            problems.append(f"does not mention {pattern!r}")
    for pattern in expect.get("excludes", []):
        if mentions(block["text"], pattern):
            problems.append(f"says {pattern!r}")
    most = expect.get("max_attempts", 2)
    if block["attempts"] > most:
        problems.append(f"{block['attempts']} attempts (max {most})")
    return problems


def run_case(case: dict[str, Any], course: Course, client: CountingClient) -> dict[str, Any]:
    from app.domain.enums import GuidanceLevel
    from app.persistence.database import get_session_factory
    from app.tutorials.generator import BlockRequest, generate_block

    before = client.total
    with get_session_factory()() as session:
        row = generate_block(
            session,
            BlockRequest(
                subtopic_id=course.subtopics[case["subtopic"]],
                recipe_id=case["recipe"],
                guidance_level=GuidanceLevel(case.get("level", "worked")),
            ),
            client=client,
            retriever=PinnedRetriever([course.chunks[s] for s in case["sections"]]),
        )
        block = {
            "status": row.status.value,
            "error": row.error,
            "text": block_text(row.payload or {}),
            "attempts": client.total - before,
        }
        session.rollback()  # the eval keeps nothing
    return {"problems": check(block, case.get("expect", {})), **block}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", action="append", help="run only these case ids")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=Path("data/eval_tutorials.json"))
    args = parser.parse_args()

    data = load_cases(args.cases, args.case)
    with fresh_database():
        from app.llm import get_structured_client
        from app.persistence.database import get_session_factory
        from app.settings_store import ModelRole, settings_for

        with get_session_factory()() as session:
            course = seed_course(session, data["course"]["material"], data["course"]["taxonomy"])
        client = CountingClient(get_structured_client(role=ModelRole.TUTORIALS))
        model = settings_for(ModelRole.TUTORIALS).llm_model
        print(f"tutorials model: {model}  ({len(data['cases'])} cases)", flush=True)
        results = run_all(data["cases"], lambda case: run_case(case, course, client))
    stored = [r for r in results if r.get("status") not in (None, "failed")]
    return report(
        results,
        out=args.out,
        header={"model": model},
        summary={
            "valid_blocks": f"{len(stored)}/{len(results)}",
            "first_attempt_valid": sum(r.get("attempts") == 1 for r in stored),
            "model_calls": client.total,
        },
    )


if __name__ == "__main__":
    sys.exit(main())
