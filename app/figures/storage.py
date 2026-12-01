"""Computed figures as files. Moved to :mod:`app.stimuli.storage` (ADR-086); re-exported here
until the figure path is retired."""

from app.stimuli.storage import MAX_SVG_BYTES, FigureStorageError, read_svg, save_svg

__all__ = ["MAX_SVG_BYTES", "FigureStorageError", "read_svg", "save_svg"]
