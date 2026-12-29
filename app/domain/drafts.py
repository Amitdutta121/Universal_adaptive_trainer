"""The classification every generated question draft carries.

Moved here from ``app.generation.schemas`` (which re-exports it) so the code-owned blueprint
registry (``app.assessment.blueprints``, ADR-086) can compose draft models without importing
the generator.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TaxonomyClaim(BaseModel):
    """The topic and subtopics the generator says its question exercises.

    Every draft carries these because the professor no longer supplies them: the
    generator is given the whole approved taxonomy and classifies its own output.
    The ids are unverified here -- :func:`~app.generation.spec.resolve_claimed_taxonomy`
    is what decides whether they name anything real.
    """

    topic_id: int = Field(
        description="Numeric id of the single topic this question belongs to.",
    )
    subtopic_ids: list[int] = Field(
        min_length=1,
        description=(
            "Numeric ids of the subtopics this question exercises. All must be "
            "subtopics of the chosen topic. Name only the subtopics the question "
            "actually assesses."
        ),
    )
