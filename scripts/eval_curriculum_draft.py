"""Curriculum drafting eval: does the drafted taxonomy follow what the professor asked for?

**Spends API: the ``generation`` role's model, one call per case (two when the counts were
missed and the drafter retries); the whole set is well under a dollar.** No database.

    python -m scripts.eval_curriculum_draft
    python -m scripts.eval_curriculum_draft --case ai_games_exact_counts

Cases live in ``tests/fixtures/curriculum_draft_cases.yaml``. Each one is a
:class:`~app.curriculum.drafting.DraftBrief` (and, for a revision, the ``current`` taxonomy and
the ``change`` asked for), checked by :func:`check`. Exit status 1 when any case fails.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from scripts.eval_common import FIXTURES, CountingClient, load_cases, mentions, report, run_all

CASES = FIXTURES / "curriculum_draft_cases.yaml"


def _texts(document: Any) -> tuple[list[str], list[str]]:
    """Every topic text and every subtopic text ("name: description")."""
    topics = [f"{t.name}: {t.description}" for t in document.topics]
    subtopics = [f"{s.name}: {s.description}" for t in document.topics for s in t.subtopics]
    return topics, subtopics


def check(document: Any, out_of_scope: list[str], expect: dict[str, Any]) -> list[str]:
    """Why the draft fails ``expect``; empty when it passes.

    Keys: ``topics`` / ``subtopics`` (``[min, max]`` counts), ``covers`` (each pattern appears
    in some topic or subtopic), ``excludes`` (no pattern appears in any), ``out_of_scope`` (each
    pattern appears in the out-of-scope list), ``keeps`` (each pattern is still a topic or
    subtopic *name*, for revisions), ``drops`` (no pattern is a topic or subtopic name).
    Duplicate names need no check: :class:`TaxonomyDocument` refuses them.
    """
    problems = []
    topics, subtopics = _texts(document)
    everything = "\n".join(topics + subtopics)
    names = [t.name for t in document.topics] + [
        s.name for t in document.topics for s in t.subtopics
    ]
    for key, count in (("topics", len(topics)), ("subtopics", len(subtopics))):
        if key in expect:
            low, high = expect[key]
            if not low <= count <= high:
                problems.append(f"{count} {key} (wanted {low}-{high})")
    for pattern in expect.get("covers", []):
        if not mentions(everything, pattern):
            problems.append(f"does not cover {pattern!r}")
    for pattern in expect.get("excludes", []):
        if mentions(everything, pattern):
            problems.append(f"includes excluded {pattern!r}")
    scope = "\n".join(out_of_scope)
    for pattern in expect.get("out_of_scope", []):
        if not mentions(scope, pattern):
            problems.append(f"{pattern!r} not listed as out of scope")
    for pattern in expect.get("keeps", []):
        if not any(mentions(name, pattern) for name in names):
            problems.append(f"revision lost {pattern!r}")
    for pattern in expect.get("drops", []):
        if any(mentions(name, pattern) for name in names):
            problems.append(f"revision kept {pattern!r}")
    return problems


def run_case(case: dict[str, Any], client: CountingClient) -> dict[str, Any]:
    from app.curriculum.drafting import DraftBrief, draft_taxonomy
    from app.curriculum.taxonomy_schema import TaxonomyDocument

    before = client.total
    current = case.get("current")
    draft = draft_taxonomy(
        DraftBrief.model_validate(case["brief"]),
        client=client,
        current=TaxonomyDocument.model_validate({"schema_version": "1", **current})
        if current
        else None,
        change=case.get("change", ""),
    )
    return {
        "problems": check(draft.document, draft.out_of_scope, case.get("expect", {})),
        "model_calls": client.total - before,
        "taxonomy": {
            t.name: [s.name for s in t.subtopics] for t in draft.document.topics
        },
        "out_of_scope": draft.out_of_scope,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", action="append", help="run only these case ids")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=Path("data/eval_curriculum_draft.json"))
    args = parser.parse_args()

    import os

    os.environ.pop("SSLKEYLOGFILE", None)  # CLAUDE.md, Gotchas
    from app.llm import get_structured_client
    from app.settings_store import ModelRole, settings_for

    cases = load_cases(args.cases, args.case)["cases"]
    client = CountingClient(get_structured_client())
    model = settings_for(ModelRole.GENERATION).llm_model
    print(f"generation model: {model}  ({len(cases)} cases)", flush=True)
    results = run_all(cases, lambda case: run_case(case, client))
    retried = sum(r.get("model_calls", 0) > 1 for r in results)
    return report(
        results,
        out=args.out,
        header={"model": model},
        summary={"model_calls": client.total, "retried_for_counts": retried,
                 "model_seconds": round(client.seconds, 1)},
    )  # fmt: skip


if __name__ == "__main__":
    sys.exit(main())
