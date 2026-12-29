"""Turning an uploaded book file into chunks (Task 5, ``docs/PARSE_SPIKE.md``).

Two parsers, chosen by ``Settings.book_parser``:

``docling``
    The parser chosen at Checkpoint A: layout-aware chunks (``HybridChunker``) that keep
    tables and code with their explanation, and one API for PDF, DOCX and PPTX. Heavy
    (CPU torch plus ~500 MB of models on first run), so it is the optional ``parse`` extra.
``pages``
    Page text packed into chunks of up to :data:`MAX_FALLBACK_CHARS`. PDF only. Already a
    dependency, so it is what runs when Docling is not installed, and in the test suite.

For a PDF the heading path comes from the PDF's own outline (``get_toc``), which matched
all 66 table-of-contents entries in the spike; Docling's own heading levels are flat. A
DOCX or PPTX takes Docling's headings as they are. A PDF with no outline gets Docling's
leaf heading, or no heading path at all from the fallback parser.

Nothing here writes rows: :class:`~app.ingestion.service.BookImportService` does, and
only once a file has parsed into at least one chunk with text.
"""

from __future__ import annotations

import functools
import importlib.util
import io
import json
import logging
import re
import zipfile
from dataclasses import dataclass
from typing import Any

import pymupdf

from app.config import get_settings
from app.domain.enums import SourceFormat
from app.errors import InvalidBookDocumentError, UnsupportedFileError

logger = logging.getLogger(__name__)

PARSER_DOCLING = "docling"
PARSER_PAGES = "pages"

#: The fallback parser's chunk size; close to the ~700-char chunks the spike measured.
MAX_FALLBACK_CHARS = 1200

#: The formats each parser reads.
FORMATS_BY_PARSER: dict[str, frozenset[SourceFormat]] = {
    PARSER_DOCLING: frozenset(
        {SourceFormat.BOOK_PDF, SourceFormat.BOOK_DOCX, SourceFormat.BOOK_PPTX}
    ),
    PARSER_PAGES: frozenset({SourceFormat.BOOK_PDF}),
}

#: The part an Office file must contain to be the format its extension claims.
_OFFICE_MAIN_PART = {
    SourceFormat.BOOK_DOCX: "word/document.xml",
    SourceFormat.BOOK_PPTX: "ppt/presentation.xml",
}


@dataclass(frozen=True)
class ParsedChunk:
    text: str
    page_start: int | None
    page_end: int | None
    heading_path: tuple[str, ...]


@dataclass(frozen=True)
class ParsedBook:
    #: From the file's own metadata; ``None`` when it states none (never guessed here).
    title: str | None
    author: str | None
    page_count: int | None
    parser: str
    chunks: list[ParsedChunk]


def docling_available() -> bool:
    return importlib.util.find_spec("docling") is not None


def resolve_parser(setting: str) -> str:
    """The parser to run for ``Settings.book_parser`` (``auto``, ``docling`` or ``pages``)."""
    if setting == PARSER_PAGES:
        return PARSER_PAGES
    if docling_available():
        return PARSER_DOCLING
    if setting == PARSER_DOCLING:
        logger.warning("BOOK_PARSER=docling but Docling is not installed; using page chunks")
    return PARSER_PAGES


def check_readable(data: bytes, source_format: SourceFormat, parser: str) -> None:
    """The quick checks, before anything is stored: the parser reads it, and it opens.

    Raises:
        UnsupportedFileError: the active parser does not read this format.
        InvalidBookDocumentError: the file is not what its extension says.
    """
    if source_format not in FORMATS_BY_PARSER[parser]:
        raise UnsupportedFileError(
            f"{source_format.value.removeprefix('book_').upper()} import needs Docling.",
            detail="Install the 'parse' extra (pip install -e .[parse]), or upload a PDF.",
        )
    if source_format is SourceFormat.BOOK_PDF:
        _open_pdf(data).close()
        return
    part = _OFFICE_MAIN_PART.get(source_format)
    if part is not None:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if part not in archive.namelist():
                    raise zipfile.BadZipFile(f"missing {part}")
        except zipfile.BadZipFile as exc:
            raise InvalidBookDocumentError(
                f"This file could not be read as a {source_format.value[5:].upper()} file.",
                detail=str(exc),
            ) from exc


def parse_book(
    data: bytes, *, filename: str, source_format: SourceFormat, parser: str
) -> ParsedBook:
    """Parse a book file into chunks, in reading order.

    Raises:
        UnsupportedFileError, InvalidBookDocumentError: as :func:`check_readable`, or no
            chunk with text came out (e.g. a scanned PDF with no text layer).
    """
    check_readable(data, source_format, parser)
    title = author = None
    page_count: int | None = None
    toc: list[tuple[int, int, str]] = []
    if source_format is SourceFormat.BOOK_PDF:
        doc = _open_pdf(data)
        try:
            title = str(doc.metadata.get("title") or "").strip() or None
            author = str(doc.metadata.get("author") or "").strip() or None
            page_count = doc.page_count
            toc = [
                (int(level), int(page), str(text).strip())
                for level, text, page in doc.get_toc(simple=True)
            ]
            chunks = _page_chunks(doc, toc) if parser == PARSER_PAGES else None
        finally:
            doc.close()
    else:
        chunks = None
    if chunks is None:
        chunks, docling_pages = _docling_chunks(data, filename, toc)
        page_count = page_count or docling_pages

    chunks = [chunk for chunk in chunks if chunk.text.strip()]
    if not chunks:
        raise InvalidBookDocumentError(
            "No text could be read from this file.",
            detail="It may be a scanned document without a text layer.",
        )
    return ParsedBook(
        title=title, author=author, page_count=page_count, parser=parser, chunks=chunks
    )


# -- outline --------------------------------------------------------------------


@dataclass(frozen=True)
class _OutlinePath:
    page: int
    title: str
    path: tuple[str, ...]


def _outline_paths(toc: list[tuple[int, int, str]]) -> list[_OutlinePath]:
    """Every outline entry with the full path of titles above and including it."""
    stack: list[str] = []
    paths: list[_OutlinePath] = []
    for level, page, title in toc:
        if not title or level < 1:
            continue
        del stack[level - 1 :]
        stack.append(title)
        paths.append(_OutlinePath(page=page, title=title, path=tuple(stack)))
    return paths


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().rstrip(".:").casefold()


def _path_at_page(paths: list[_OutlinePath], page: int | None) -> tuple[str, ...]:
    """The path of the last outline entry that starts on or before ``page``."""
    if page is None:
        return ()
    found: tuple[str, ...] = ()
    for entry in paths:
        if 0 < entry.page <= page:
            found = entry.path
    return found


def _heading_path(
    paths: list[_OutlinePath], headings: list[str], page: int | None
) -> tuple[str, ...]:
    """A chunk's path: its leaf heading matched to the outline, else where its page sits."""
    if not paths:
        return tuple(headings)
    if headings:
        leaf = _normalise(headings[-1])
        matches = [entry for entry in paths if _normalise(entry.title) == leaf]
        if matches:
            return min(matches, key=lambda entry: abs(entry.page - (page or entry.page))).path
    return _path_at_page(paths, page)


# -- parsers --------------------------------------------------------------------


def _open_pdf(data: bytes) -> pymupdf.Document:
    try:
        return pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # pymupdf raises its own, undocumented exception types
        raise InvalidBookDocumentError(
            "This file could not be read as a PDF.", detail=str(exc)
        ) from exc


def _page_chunks(doc: pymupdf.Document, toc: list[tuple[int, int, str]]) -> list[ParsedChunk]:
    """Each page's paragraphs, packed into chunks of up to :data:`MAX_FALLBACK_CHARS`.

    A section that starts mid-page owns only the paragraphs from its heading on, and a chunk
    never spans two sections (:func:`_anchor_outline`). A single paragraph longer than the
    limit stays whole; the embedder truncates it.
    """
    raw = [
        [b for b in doc[index].get_text("dict", sort=True)["blocks"] if b.get("type") == 0]
        for index in range(doc.page_count)
    ]
    body = _body_size(raw)
    pages = [_page_blocks(blocks, body) for blocks in raw]
    anchors = _anchor_outline(_outline_paths(toc), pages)
    chunks: list[ParsedChunk] = []
    heading_path: tuple[str, ...] = ()
    for index, blocks in enumerate(pages):
        page = index + 1
        buffer = ""
        for slot, block in enumerate(blocks):
            path = anchors.get((index, slot), heading_path)
            if path != heading_path:
                if buffer:
                    chunks.append(ParsedChunk(buffer, page, page, heading_path))
                    buffer = ""
                heading_path = path
            if not block.text:
                continue
            if buffer and len(buffer) + len(block.text) + 2 > MAX_FALLBACK_CHARS:
                chunks.append(ParsedChunk(buffer, page, page, heading_path))
                buffer = ""
            buffer = f"{buffer}\n\n{block.text}" if buffer else block.text
        if buffer:
            chunks.append(ParsedChunk(buffer, page, page, heading_path))
    return chunks


@dataclass(frozen=True)
class _Block:
    text: str
    #: Larger than the body text, or bold: a block an outline title may be matched to.
    heading_like: bool


#: Leading section numbering ("5.4", "5.4.", "Chapter 3") ignored when matching a title.
_NUMBERING = re.compile(r"^(?:chapter\s+)?\d+(?:\.\d+)*\.?\s+")
_BOLD = 16
#: How many pages from the one an outline entry names its heading is looked for in.
_TITLE_WINDOW_PAGES = 2


def _title_key(text: str) -> str:
    return _NUMBERING.sub("", _normalise(text))


def _visible_spans(block: dict) -> list[dict]:
    return [s for line in block["lines"] for s in line["spans"] if s["text"].strip()]


def _body_size(raw: list[list[dict]]) -> float:
    """The font size most of the document's characters are set in (measured book-wide: a
    page of code is mostly a smaller monospace, which would make its running header look
    like a heading)."""
    weight: dict[float, int] = {}
    for blocks in raw:
        for block in blocks:
            for span in _visible_spans(block):
                size = round(span["size"], 1)
                weight[size] = weight.get(size, 0) + len(span["text"])
    return max(weight, key=weight.__getitem__) if weight else 0.0


def _page_blocks(blocks: list[dict], body: float) -> list[_Block]:
    """A page's text blocks (PyMuPDF's paragraphs) in reading order, with heading styling."""
    spans = [_visible_spans(b) for b in blocks]
    out: list[_Block] = []
    for block, group in zip(blocks, spans, strict=True):
        # Spans of one line abut; lines are separate (as the "blocks" text has them).
        lines = ("".join(s["text"] for s in line["spans"]) for line in block["lines"])
        text = " ".join(" ".join(lines).split())
        heading = bool(group) and (
            max(s["size"] for s in group) > body + 0.5 or all(s["flags"] & _BOLD for s in group)
        )
        out.append(_Block(text, heading))
    return out


def _anchor_outline(
    paths: list[_OutlinePath], pages: list[list[_Block]]
) -> dict[tuple[int, int], tuple[str, ...]]:
    """Where each outline entry's section starts, as (page index, block index) -> its path.

    An entry is placed at the first heading-styled block, at or after the previous entry,
    whose text is its title (section numbers ignored): within :data:`_TITLE_WINDOW_PAGES`
    of the page the outline names or, for an outline whose entries mostly name one page,
    anywhere after the previous entry. An entry whose title is not found starts at the top
    of the page the outline names, as before.
    """
    order = [(p, b) for p, blocks in enumerate(pages) for b in range(len(blocks))]
    keys = [_title_key(pages[p][b].text) if pages[p][b].heading_like else None for p, b in order]
    # First block index at or after each page; a page with no text points at the next one.
    page_start = [len(order)] * (len(pages) + 1)
    for i in range(len(order) - 1, -1, -1):
        page_start[order[i][0]] = i
    for p in range(len(pages) - 1, -1, -1):
        page_start[p] = min(page_start[p], page_start[p + 1])
    anchors: dict[tuple[int, int], tuple[str, ...]] = {}
    # An outline whose entries mostly name one page (every bookmark at page 1) gives no page
    # to trust: its titles are searched for anywhere after the previous one. Otherwise only
    # near the named page, so a title like "Introduction" is not taken from a later chapter.
    declared_pages = [entry.page for entry in paths]
    degenerate = bool(paths) and (
        max(declared_pages.count(p) for p in set(declared_pages)) > len(paths) / 2
    )
    cursor = 0
    for entry in paths:
        title = _title_key(entry.title)
        declared = page_start[min(max(entry.page - 1, 0), len(pages))]
        window_end = page_start[min(max(entry.page - 1, 0) + _TITLE_WINDOW_PAGES, len(pages))]
        start, end = (cursor, len(order)) if degenerate else (max(cursor, declared), window_end)
        found = next((i for i in range(start, end) if keys[i] == title), None)
        if found is None:
            if entry.page < 1 or declared >= len(order) or declared < cursor:
                continue
            found = declared
        cursor = found
        anchors[order[found]] = entry.path
    return anchors


def _docling_artifacts() -> str | None:
    """The local model folder when it has been downloaded, else ``None`` (Docling fetches them)."""
    path = get_settings().docling_artifacts_path
    if path.is_dir() and any(path.iterdir()):
        return str(path)
    logger.warning(
        "Docling models are not in %s; downloading them from the Hugging Face Hub. "
        "Run `python -m scripts.download_docling_models` to keep them locally.",
        path,
    )
    return None


@functools.cache
def _docling_converter() -> Any:
    """One converter per process: building it loads the layout models."""
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # OCR off: textbooks are born-digital, and OCR only adds time (PARSE_SPIKE.md).
    options = PdfPipelineOptions(
        do_ocr=False, do_table_structure=True, artifacts_path=_docling_artifacts()
    )
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


#: ``HybridChunker``'s own default tokenizer, named so it can be loaded from the local cache.
_CHUNKER_TOKENIZER = "sentence-transformers/all-MiniLM-L6-v2"


@functools.cache
def _docling_chunker() -> Any:
    """The chunker, with its tokenizer from the local model folder or cache when it is there.

    The default ``HybridChunker()`` asks the Hugging Face Hub about the tokenizer every time it
    is built, so an import failed whenever the Hub was unreachable or the stored HF token was
    invalid, even with the tokenizer cached. ``scripts.download_docling_models`` saves it under
    ``Settings.docling_artifacts_path``; otherwise only a missing tokenizer is downloaded.
    """
    from docling.chunking import HybridChunker
    from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer

    local = get_settings().docling_artifacts_path / _CHUNKER_TOKENIZER.replace("/", "--")
    if local.is_dir():
        # Docling reads the limit from this file on the Hub; read the local copy instead.
        config = json.loads((local / "sentence_bert_config.json").read_text(encoding="utf-8"))
        tokenizer = HuggingFaceTokenizer.from_pretrained(
            model_name=str(local), max_tokens=int(config["max_seq_length"])
        )
        return HybridChunker(tokenizer=tokenizer)
    try:
        tokenizer = HuggingFaceTokenizer.from_pretrained(
            model_name=_CHUNKER_TOKENIZER, local_files_only=True
        )
    except OSError:
        tokenizer = HuggingFaceTokenizer.from_pretrained(model_name=_CHUNKER_TOKENIZER)
    return HybridChunker(tokenizer=tokenizer)


def _docling_chunks(
    data: bytes, filename: str, toc: list[tuple[int, int, str]]
) -> tuple[list[ParsedChunk], int | None]:
    from docling.datamodel.base_models import DocumentStream

    try:
        result = _docling_converter().convert(
            DocumentStream(name=filename, stream=io.BytesIO(data))
        )
    except Exception as exc:  # Docling wraps parser failures in several exception types
        raise InvalidBookDocumentError("This file could not be parsed.", detail=str(exc)) from exc
    document = result.document
    paths = _outline_paths(toc)
    chunks: list[ParsedChunk] = []
    for chunk in _docling_chunker().chunk(dl_doc=document):
        pages = sorted({prov.page_no for item in chunk.meta.doc_items for prov in item.prov})
        start, end = (pages[0], pages[-1]) if pages else (None, None)
        headings = list(chunk.meta.headings or [])
        chunks.append(ParsedChunk(chunk.text, start, end, _heading_path(paths, headings, start)))
    page_count = len(document.pages) or None
    return chunks, page_count
