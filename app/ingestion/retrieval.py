"""Source retrieval: reading chunks back out, with citations.

This is the interface question generation and the judges use to fetch grounding text. It
returns domain objects rather than ORM rows, and every chunk it hands out can cite the
book, heading path and pages it came from (:meth:`app.domain.chunks.Chunk.citation`).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.chunks import Chunk
from app.persistence.models import ChunkRow
from app.persistence.repositories import ChunkRepository


def chunk_from_row(row: ChunkRow) -> Chunk:
    """Convert a chunk row, with its book loaded, into its domain form."""
    chunk = Chunk.model_validate(row)
    return chunk.model_copy(update={"book_title": row.book.title})


class SourceRetrieval:
    """Reads a book's chunks for grounding and display."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._chunks = ChunkRepository(session)

    def get_chunk(self, chunk_id: str) -> Chunk:
        """One chunk of any version, with its book title for citation.

        Raises:
            NotFoundError: if no such chunk exists.
        """
        return chunk_from_row(self._chunks.get(chunk_id))

    def grounding(self, chunk_id: str) -> tuple[Chunk, str]:
        """A chunk and the text a question is grounded in: it plus its neighbours.

        A chunk is about a thousand characters and often starts or ends mid-sentence (a
        definition one chunk before, a sentence cut off). The previous and next chunk of the
        same book version complete it. Generation, the judges and the generatability check
        all read this text, so they agree on what the source teaches.
        """
        chunk = self.get_chunk(chunk_id)
        rows = self._session.scalars(
            select(ChunkRow)
            .where(
                ChunkRow.book_id == chunk.book_id,
                ChunkRow.book_version == chunk.book_version,
                ChunkRow.ordinal.in_((chunk.ordinal - 1, chunk.ordinal, chunk.ordinal + 1)),
            )
            .order_by(ChunkRow.ordinal)
        ).all()
        text = "\n\n".join(row.text for row in rows) if rows else chunk.text
        return chunk, text

    def chunks_in_book(self, book_id: int, *, page: int | None = None) -> list[Chunk]:
        """The current version's chunks in reading order; with ``page``, those covering it."""
        return [chunk_from_row(row) for row in self._chunks.list_for_book(book_id, page=page)]
