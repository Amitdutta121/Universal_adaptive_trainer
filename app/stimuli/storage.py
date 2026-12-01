"""SVG stimuli as files: the database keeps only a key (ADR-080 decision 4, ADR-086).

Keys are ``<course_id>/<sha256>.svg`` under ``settings.figure_dir``: content-addressed, so the
same SVG is stored once, and unguessable, so the public figure route cannot be enumerated.
Moving to object storage later replaces this module only. Moved from ``app.figures.storage``
(which re-exports it).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.config import get_settings
from app.stimuli.schema import FIGURE_KEY

#: Larger than any plot the generator should draw (real ones are 8-13 KB).
MAX_SVG_BYTES = 512 * 1024


class FigureStorageError(ValueError):
    """An SVG that may not be stored, or a key that is not a stored figure."""


def _path(key: str) -> Path:
    if not FIGURE_KEY.match(key):
        raise FigureStorageError(f"not a figure key: {key!r}")
    root = Path(get_settings().figure_dir).resolve()
    path = (root / key).resolve()
    if not path.is_relative_to(root):  # belt and braces: the regex already forbids it
        raise FigureStorageError(f"not a figure key: {key!r}")
    return path


def svg_problems(svg: object) -> list[str]:
    """Why ``svg`` may not be stored as an SVG stimulus; empty when it may."""
    if not isinstance(svg, str):
        return ["the SVG must be the SVG document text"]
    size = len(svg.encode("utf-8"))
    if size > MAX_SVG_BYTES:
        return [f"the SVG is {size} bytes; the limit is {MAX_SVG_BYTES}"]
    head = svg.lstrip()[:5].lower()
    if not (head.startswith("<svg") or head.startswith("<?xml")):
        return ["the figure is not an SVG (it must start with <svg or <?xml)"]
    if "<script" in svg.lower():
        return ["the SVG may not contain a script"]
    return []


def svg_key(course_id: int, svg: str) -> str:
    """The key :func:`save_svg` stores ``svg`` under, without writing anything."""
    if isinstance(course_id, bool) or not isinstance(course_id, int) or course_id < 0:
        raise FigureStorageError("course_id must be a non-negative integer")
    return f"{course_id}/{hashlib.sha256(svg.encode('utf-8')).hexdigest()}.svg"


def save_svg(course_id: int, svg: str) -> str:
    """Store ``svg`` for ``course_id`` and return its key."""
    key = svg_key(course_id, svg)
    problems = svg_problems(svg)
    if problems:
        raise FigureStorageError(problems[0])
    path = _path(key)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(svg.encode("utf-8"))
    return key


def read_svg(key: str) -> bytes:
    """The stored SVG for ``key``. ``FileNotFoundError`` when there is none."""
    return _path(key).read_bytes()
