"""What the component evals share: a fresh database, a seeded course, a counting client, a report.

Used by ``eval_curriculum_draft``, ``eval_question_generation``, ``eval_judges`` and
``eval_tutorials``. Each eval measures one component with the real model of its role, on a
fresh SQLite file in a temporary folder; nothing touches ``data/adaptive_trainer.db``.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def load_cases(path: Path, only: list[str] | None = None) -> dict[str, Any]:
    """The YAML file, with ``cases`` narrowed to ``only`` when given. A ``course_file`` key
    (relative to the file) is read into ``course``, so several evals share one course."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "course_file" in data:
        data["course"] = yaml.safe_load(
            (path.parent / data["course_file"]).read_text(encoding="utf-8")
        )
    if only:
        data["cases"] = [c for c in data["cases"] if c["id"] in set(only)]
    return data


# -- A client that counts what it costs ---------------------------------------------------------

#: Seconds to wait before each retry of a rate-limited call; ``None`` ends the retries.
RATE_LIMIT_WAITS: tuple[float | None, ...] = (15, 30, 60, 90, None)


def _rate_limited(exc: Exception) -> bool:
    """A provider HTTP 429 (the app wraps it in ``LLMRequestError``)."""
    text = f"{exc} {getattr(exc, 'detail', '') or ''}"
    return "429" in text or "RateLimit" in type(exc).__name__


class CountingClient:
    """Wraps a structured client; counts calls and seconds per reply model."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.lock = threading.Lock()
        self.calls: dict[str, int] = {}
        self.seconds = 0.0

    @property
    def description(self) -> str:
        return self.inner.description

    @property
    def total(self) -> int:
        return sum(self.calls.values())

    def complete_structured(self, *, system, prompt, response_model, history=()):
        started = time.monotonic()
        try:
            kwargs = {"history": history} if history else {}
            for wait in RATE_LIMIT_WAITS:
                try:
                    return self.inner.complete_structured(
                        system=system, prompt=prompt, response_model=response_model, **kwargs
                    )
                except Exception as exc:
                    # A provider quota is not something the component did: wait it out
                    # rather than score it as a failed case. Anything else is the result.
                    if not _rate_limited(exc) or wait is None:
                        raise
                    time.sleep(wait)
            raise AssertionError("unreachable")
        finally:
            with self.lock:
                name = response_model.__name__
                self.calls[name] = self.calls.get(name, 0) + 1
                self.seconds += time.monotonic() - started


# -- A fresh database and a seeded course ---------------------------------------------------------


@contextmanager
def fresh_database() -> Iterator[None]:
    """Point the app at a new migrated SQLite file for the duration of the block."""
    import tempfile

    from app.config import get_settings
    from app.persistence import database

    # A key-log pipe set on this machine breaks TLS to the provider (CLAUDE.md, Gotchas).
    os.environ.pop("SSLKEYLOGFILE", None)
    with tempfile.TemporaryDirectory() as folder:
        os.environ["DATABASE_URL"] = f"sqlite:///{(Path(folder) / 'eval.db').as_posix()}"
        os.environ["BOOK_UPLOAD_DIR"] = str(Path(folder) / "books")
        get_settings.cache_clear()
        database.reset_engine_for_testing()
        database.init_db(database.get_engine())
        try:
            yield
        finally:
            database.reset_engine_for_testing()  # releases the file so the folder can go


@dataclass
class Course:
    """A seeded book and approved taxonomy; ids by the names the case file uses."""

    version_id: int
    chunks: dict[str, str]  # section key -> chunk id
    subtopics: dict[str, int]  # subtopic name -> id
    topics: dict[str, int] = field(default_factory=dict)  # topic name -> id


def seed_course(session: Any, material: dict[str, Any], taxonomy: dict[str, Any]) -> Course:
    """Store ``material`` (``title``, ``sections: {key: text}``) as one chunk per section and
    import ``taxonomy`` (``label``, ``topics: [{name, subtopics: [{name, description}]}]``)
    as an approved curriculum version. Commits."""
    from app.config import get_settings
    from app.curriculum import TaxonomyImportService
    from tests.book_documents import chunked_book

    keys = list(material["sections"])
    book = chunked_book(
        session,
        {
            "title": material["title"],
            "chapters": [
                {"title": material["title"],
                 "sections": [{"title": k, "text": material["sections"][k]} for k in keys]}
            ],
        },
    )  # fmt: skip
    document = {"schema_version": "1", **taxonomy}
    version = TaxonomyImportService(session, get_settings()).import_upload(
        filename="taxonomy.json", data=json.dumps(document).encode()
    )
    session.commit()
    chunks = sorted(book.chunks, key=lambda c: c.ordinal)
    return Course(
        version_id=version.id,
        chunks={key: chunk.id for key, chunk in zip(keys, chunks, strict=True)},
        subtopics={s.name: s.id for t in version.topics for s in t.subtopics},
        topics={t.name: t.id for t in version.topics},
    )


# -- Checks shared by the case files -----------------------------------------------------------


def mentions(text: str, pattern: str) -> bool:
    """Case-insensitive regex search; the case files write plain words or regexes."""
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


# -- Running and reporting ---------------------------------------------------------------------


def run_all(
    cases: list[dict[str, Any]], run_case: Callable[[dict[str, Any]], dict[str, Any]]
) -> list[dict[str, Any]]:
    """Run each case in order; a crash fails that case and the run goes on."""
    results = []
    for case in cases:
        started = time.monotonic()
        try:
            result = run_case(case)
        except Exception as exc:
            result = {"problems": [f"run failed: {type(exc).__name__}: {exc}"]}
        result = {
            "id": case["id"],
            "category": case.get("category", ""),
            "passed": not result.get("problems"),
            "seconds": round(time.monotonic() - started, 1),
            **result,
        }
        print(f"[{'PASS' if result['passed'] else 'FAIL'}] {case['id']} ({result['seconds']}s)",
              flush=True)  # fmt: skip
        results.append(result)
    return results


def report(
    results: list[dict[str, Any]],
    *,
    out: Path,
    header: dict[str, Any],
    summary: dict[str, Any] | None = None,
) -> int:
    """Write the JSON, print problems and per-category pass counts; exit status 1 on a fail."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({**header, "summary": summary or {}, "results": results}, indent=2, default=str),
        encoding="utf-8",
    )
    for r in results:
        if not r["passed"]:
            print(f"FAIL  {r['id']}")
            for problem in r["problems"]:
                print(f"        - {problem}")
    passed = sum(r["passed"] for r in results)
    by_category: dict[str, list[bool]] = {}
    for r in results:
        by_category.setdefault(r["category"], []).append(r["passed"])
    print(f"\n{passed}/{len(results)} cases passed")
    for category, marks in sorted(by_category.items()):
        print(f"  {category:<22} {sum(marks)}/{len(marks)}")
    for key, value in (summary or {}).items():
        print(f"  {key}: {value}")
    print(f"details: {out}")
    return 0 if passed == len(results) else 1
