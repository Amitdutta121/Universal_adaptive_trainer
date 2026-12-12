"""Multi-domain chunk retrieval eval: can retrieval find the exact chunk a question came from?

The page-overlap gold set (``scripts/build_retrieval_gold.py``) covers one Python book, and
``scripts/eval_reranking.py`` grades chunks for one course's subtopics. This set spans six
computer-science domains in one index, so every query also competes with other subjects'
chunks. It is built section by section from each PDF's own outline:

1. **import** (spends nothing): imports every PDF in ``data/eval_books/`` into a separate
   database (``data/eval_multidomain.db``) with the app's own ``BookImportService``, so the
   chunks and heading paths are exactly what production makes. The dev database is untouched.
2. **build** (spends LLM: one call per sampled section, ``--per-book`` x 6): samples leaf
   sections of each book's outline, picks one chunk inside each section, and asks the model
   for one student-style question answered by that chunk, in the student's own words.
   Passages that are exercises, references or fragments are skipped by the model.
3. **score** (spends one embedding per query, plus embedding all chunks once): searches all
   six books at once and reports, per configuration and per domain:

   * chunk@1 / chunk@5 / MRR@10 -- the exact source chunk is in the top k;
   * page@1 -- the top chunk is on the source chunk's page (a neighbouring split counts);
   * section@5 -- some top-5 chunk lies in the source section's pages;
   * wrong-book@1 -- the top chunk is from another book (cross-domain confusion).

   ``--rerank minilm bge-base`` also reorders each first stage's top 20 with the local
   cross-encoders of ``scripts/eval_reranking.py`` (CPU, no API).

    python -m scripts.eval_multidomain_retrieval import
    python -m scripts.eval_multidomain_retrieval build --per-book 25
    python -m scripts.eval_multidomain_retrieval score --rerank minilm

Caveat: questions are written by an LLM from the chunk itself, so they share more vocabulary
with it than a real student's would. Treat the absolute numbers as an upper bound; the
comparison between configurations and domains is the useful part.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BOOKS_DIR = ROOT / "data" / "eval_books"
DB_PATH = ROOT / "data" / "eval_multidomain.db"
GOLD = ROOT / "tests" / "fixtures" / "retrieval_gold_multidomain.json"
RESULTS = ROOT / "data" / "eval_multidomain_results.json"

#: File stem -> (title, domain). Open-licensed books, downloaded by hand (see docs).
BOOKS = {
    "ods_python": ("Open Data Structures (Python)", "data structures"),
    "dmoi_discrete_math": ("Discrete Mathematics: An Open Introduction", "discrete math"),
    "joy_of_crypto": ("The Joy of Cryptography", "cryptography"),
    "dordal_networks": ("An Introduction to Computer Networks", "networking"),
    "think_os": ("Think OS", "operating systems"),
    "islp_ml": ("An Introduction to Statistical Learning (Python)", "machine learning"),
}

#: Outline titles that are not teaching sections.
SKIP_TITLE = re.compile(
    r"exercise|problem|index|bibliograph|reference|contents|preface|acknowledg|licens|edition|"
    r"appendix|appendic|back matter|front matter|lab\b|discussion and|notes|further reading|"
    r"summary|solutions?|hints|investigate|classroom|about this|how to use",
    re.I,
)
#: A chunk shorter than this is usually a caption, a heading or a code fragment.
MIN_CHUNK_CHARS = 600
#: First-stage candidates kept per query (and reordered by a cross-encoder).
CANDIDATES = 20

QUESTION_SYSTEM = (
    "You write search queries for a retrieval test over computer-science textbooks. You get one "
    "passage from a book. Write ONE question a student studying this subject might type into a "
    "course search box, whose answer is found in this passage specifically (not something the "
    "whole chapter covers in general). Write it the way a student would, in your own words: do "
    "not copy any run of more than three words from the passage, and do not reuse the section "
    "title. Set usable to false, with an empty question, when the passage is mostly exercises, "
    "references, a table of contents, licensing, code with no explanation, or too fragmentary "
    "to ask a specific question about."
)


def _point_at_eval_db(db: Path) -> None:
    """Route the app's settings to the eval database and upload folder before any app import."""
    os.environ["DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
    os.environ["BOOK_UPLOAD_DIR"] = str(BOOKS_DIR / "stored")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _eval_books(session):
    from sqlalchemy import select

    from app.persistence.models import BookRow

    rows = list(session.scalars(select(BookRow).order_by(BookRow.id)))
    by_stem = {}
    for row in rows:
        stem = Path(row.original_filename or "").stem
        if stem in BOOKS:
            by_stem[stem] = row
    return by_stem


# -- import -------------------------------------------------------------------------------


def import_books() -> None:
    from app.ingestion.service import BookImportService
    from app.persistence.database import get_session_factory, init_db

    init_db()
    session = get_session_factory()()
    have = _eval_books(session)
    for stem, (title, domain) in BOOKS.items():
        path = BOOKS_DIR / f"{stem}.pdf"
        if stem in have:
            print(f"{stem:20} already imported (book {have[stem].id})")
            continue
        if not path.exists():
            sys.exit(f"Missing {path}")
        start = time.perf_counter()
        book = BookImportService(session).import_upload(
            filename=path.name, data=path.read_bytes(), title=title
        )
        session.commit()
        from app.persistence.repositories import ChunkRepository

        n = len(ChunkRepository(session).list_for_book(book.id))
        print(f"{stem:20} book {book.id}, {n} chunks, {time.perf_counter() - start:.0f}s ({domain})")


# -- build --------------------------------------------------------------------------------


def _leaf_sections(path: Path) -> list[tuple[str, int, int]]:
    """``(title path, first page, last page)`` of each leaf entry of the PDF's outline."""
    import pymupdf

    doc = pymupdf.open(path)
    toc = [(lvl, title.strip(), page) for lvl, title, page in doc.get_toc(simple=True)]
    sections, stack = [], []
    for i, (level, title, page) in enumerate(toc):
        stack = [*stack[: level - 1], title]
        nxt = toc[i + 1] if i + 1 < len(toc) else None
        if nxt and nxt[0] > level:
            continue  # not a leaf
        last = max(page, (nxt[2] - 1) if nxt else page)
        if page < 1 or page > doc.page_count or last - page > 15:
            continue
        if any(SKIP_TITLE.search(t) for t in stack):
            continue
        sections.append((" > ".join(stack), page, min(last, doc.page_count)))
    return sections


def build(per_book: int, seed: int) -> None:
    from pydantic import BaseModel

    from app.llm.client import get_structured_client
    from app.persistence.database import get_session_factory
    from app.persistence.repositories import ChunkRepository
    from app.settings_store import ModelRole

    class _Question(BaseModel):
        usable: bool
        question: str

    session = get_session_factory()()
    books = _eval_books(session)
    if len(books) != len(BOOKS):
        sys.exit("Run `import` first: not every eval book is in the eval database.")
    client = get_structured_client(role=ModelRole.JUDGES, temperature=0)
    gold = {
        "about": (
            "Multi-domain chunk retrieval gold set. Each query was written by an LLM from one "
            "chunk inside one outline section; gold = that chunk. Built by "
            "scripts/eval_multidomain_retrieval.py."
        ),
        "writer": client.description,
        "seed": seed,
        "books": {
            stem: {"title": BOOKS[stem][0], "domain": BOOKS[stem][1], "checksum": b.checksum_sha256}
            for stem, b in books.items()
        },
        "entries": [],
    }
    if GOLD.exists():  # resumable: a section already asked about on the same imports is kept
        previous = json.loads(GOLD.read_text(encoding="utf-8"))
        if previous.get("books") == gold["books"] and previous.get("seed") == seed:
            gold["entries"] = previous["entries"]
    done = {(e["book"], e["section"]) for e in gold["entries"]}

    for stem, book in books.items():
        rng = random.Random(f"{seed}:{stem}")
        chunks = ChunkRepository(session).list_for_book(book.id)
        sections = _leaf_sections(BOOKS_DIR / f"{stem}.pdf")
        rng.shuffle(sections)
        kept = sum(e["book"] == stem for e in gold["entries"])
        for title, first, last in sections:
            if kept >= per_book:
                break
            if (stem, title) in done:
                continue
            inside = [
                c for c in chunks
                if c.page_start and first <= c.page_start <= last and len(c.text) >= MIN_CHUNK_CHARS
            ]
            if not inside:
                continue
            chunk = rng.choice(inside)
            answer = client.complete_structured(
                system=QUESTION_SYSTEM,
                prompt=(
                    f"Subject: {BOOKS[stem][1]}\nSection title (do not reuse): {title}\n\n"
                    f"Passage:\n{chunk.text}"
                ),
                response_model=_Question,
            )
            done.add((stem, title))
            if not answer.usable or not answer.question.strip():
                print(f"  skip  {stem:18} {title[:60]}")
                continue
            gold["entries"].append(
                {
                    "book": stem,
                    "domain": BOOKS[stem][1],
                    "section": title,
                    "section_pages": [first, last],
                    "chunk_id": chunk.id,
                    "chunk_pages": [chunk.page_start, chunk.page_end or chunk.page_start],
                    "chunk_sha": _sha(chunk.text),
                    "query": answer.question.strip(),
                }
            )
            kept += 1
            GOLD.write_text(json.dumps(gold, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"  {kept:3}  {stem:18} {answer.question.strip()[:80]}")
    print(f"Wrote {GOLD}: {len(gold['entries'])} queries")


# -- score --------------------------------------------------------------------------------


def _metrics(entry: dict, ranked: list, rows: dict, book_ids: dict) -> dict[str, float]:
    gold_id = entry["chunk_id"]
    ids = [r for r in ranked]
    rank = next((i for i, cid in enumerate(ids[:10], 1) if cid == gold_id), None)
    lo, hi = entry["chunk_pages"]
    s_lo, s_hi = entry["section_pages"]
    gold_book = book_ids[entry["book"]]

    def on_page(cid):
        row = rows[cid]
        return row.book_id == gold_book and row.page_start is not None and (
            row.page_start <= hi and (row.page_end or row.page_start) >= lo
        )

    def in_section(cid):
        row = rows[cid]
        return row.book_id == gold_book and row.page_start is not None and (
            s_lo <= row.page_start <= s_hi
        )

    return {
        "chunk@1": float(bool(ids) and ids[0] == gold_id),
        "chunk@5": float(gold_id in ids[:5]),
        "MRR@10": 1 / rank if rank else 0.0,
        "page@1": float(bool(ids) and on_page(ids[0])),
        "section@5": float(any(in_section(c) for c in ids[:5])),
        "wrong-book@1": float(bool(ids) and rows[ids[0]].book_id != gold_book),
    }


def score(rerankers: list[str]) -> None:
    from sqlalchemy import select

    from app.config import get_settings
    from app.persistence.database import get_session_factory
    from app.persistence.models import ChunkRow
    from app.persistence.repositories import ChunkRepository
    from app.retrieval import ChunkEmbeddingStore, ChunkRetriever, get_embedder
    from app.retrieval.chunks import embedding_text

    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    session = get_session_factory()()
    books = _eval_books(session)
    for stem, meta in gold["books"].items():
        if stem not in books or books[stem].checksum_sha256 != meta["checksum"]:
            sys.exit(f"{stem} is not the import the gold set was built on.")
    book_ids = {stem: b.id for stem, b in books.items()}
    all_ids = list(book_ids.values())
    current = ChunkRepository(session).current_ids(all_ids)
    rows = {r.id: r for r in session.scalars(select(ChunkRow).where(ChunkRow.id.in_(current)))}
    stale = [e for e in gold["entries"] if e["chunk_id"] not in rows
             or _sha(rows[e["chunk_id"]].text) != e["chunk_sha"]]
    if stale:
        sys.exit(f"{len(stale)} gold chunks changed since the set was built: rebuild it.")
    entries = gold["entries"]

    settings = get_settings()
    store = ChunkEmbeddingStore(session, get_embedder(settings))
    stages: dict[str, dict[int, list[str]]] = {}
    for mode in ("dense", "hybrid"):
        retriever = ChunkRetriever(session, store, hybrid=mode == "hybrid")
        stages[mode] = {
            i: [h.chunk_id for h in retriever.search(e["query"], book_ids=all_ids, top_k=CANDIDATES)]
            for i, e in enumerate(entries)
        }
    configs = dict(stages)
    if rerankers:
        from scripts.eval_reranking import RERANKERS, _Reranker

        for key in rerankers:
            model = _Reranker(RERANKERS[key])
            for mode in ("dense", "hybrid"):
                reordered = {}
                for i, e in enumerate(entries):
                    ids = stages[mode][i]
                    scores = model.scores(e["query"], [embedding_text(rows[c]) for c in ids])
                    order = sorted(zip(scores, range(len(ids)), strict=True), reverse=True)
                    reordered[i] = [ids[j] for _, j in order]
                configs[f"{mode} + {key}"] = reordered

    names = ["chunk@1", "chunk@5", "MRR@10", "page@1", "section@5", "wrong-book@1"]
    per_config = {
        label: [_metrics(e, ranked[i], rows, book_ids) for i, e in enumerate(entries)]
        for label, ranked in configs.items()
    }

    def mean(ms):
        return {n: sum(m[n] for m in ms) / len(ms) for n in names}

    print(f"{len(entries)} queries over {len(rows)} chunks in {len(books)} books, "
          f"embedder {settings.embedding_model}\n")
    print(f"| configuration | {' | '.join(names)} |\n|---|{'---|' * len(names)}")
    for label, ms in per_config.items():
        m = mean(ms)
        print(f"| {label} | " + " | ".join(f"{m[n]:.3f}" for n in names) + " |")

    domains = sorted({e["domain"] for e in entries})
    for label in per_config:
        if label not in ("hybrid",) and label != list(per_config)[-1]:
            continue
        print(f"\nBy domain, {label}\n")
        print(f"| domain | n | {' | '.join(names)} |\n|---|---|{'---|' * len(names)}")
        for d in domains:
            ms = [m for m, e in zip(per_config[label], entries, strict=True) if e["domain"] == d]
            m = mean(ms)
            print(f"| {d} | {len(ms)} | " + " | ".join(f"{m[n]:.3f}" for n in names) + " |")

    RESULTS.write_text(
        json.dumps(
            [
                {
                    **e,
                    "ranked": {
                        label: [
                            {"chunk_id": c, "book": rows[c].book_id, "page": rows[c].page_start}
                            for c in ranked[i][:5]
                        ]
                        for label, ranked in configs.items()
                    },
                }
                for i, e in enumerate(entries)
            ],
            indent=1,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nPer-query top-5 written to {RESULTS}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", type=Path, default=DB_PATH)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("import")
    b = sub.add_parser("build")
    b.add_argument("--per-book", type=int, default=25)
    b.add_argument("--seed", type=int, default=7)
    s = sub.add_parser("score")
    s.add_argument("--rerank", nargs="*", default=[], choices=["minilm", "bge-base", "bge-v2-m3"])
    args = parser.parse_args(argv)
    _point_at_eval_db(args.db)
    if args.command == "import":
        import_books()
    elif args.command == "build":
        build(args.per_book, args.seed)
    else:
        score(args.rerank)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
