"""The boundary of what can be made for a course, as the drafter and the agent read it (ADR-077)."""

from __future__ import annotations

from app.assessment.blueprints import BLUEPRINTS, offerable_blueprints
from app.curriculum.capabilities import capabilities_text
from app.curriculum.drafting import DRAFT_SYSTEM_PROMPT, DraftBrief, draft_user_prompt
from app.domain.enums import TutorialRenderer


def test_the_boundary_lists_every_offerable_blueprint_and_every_renderer() -> None:
    text = capabilities_text()
    offerable = {blueprint.id for blueprint in offerable_blueprints()}
    for blueprint in BLUEPRINTS:
        line = f"  - {blueprint.label} (the student"
        assert (line in text) == (blueprint.id in offerable), blueprint.id
    # Grouped, with the exact Python-only execution boundary.
    for heading in ("Quick checks:", "Code and execution:", "Visual and data", "Programmatic"):
        assert f"- {heading}" in text
    assert "any language other than Python" in text and "pseudocode" in text
    assert len(list(TutorialRenderer)) <= text.count("\n- ")
    # New recipes and styles can be made; only their parts are fixed.
    assert "can be drafted at any time" in text
    assert "Outside the boundary" in text


def test_the_boundary_names_no_subject() -> None:
    text = capabilities_text().lower()
    for subject in ("unity", "game", "biology", "physics", "statistics", "networking", "database"):
        assert subject not in text


def test_the_drafter_is_given_the_boundary_and_told_to_list_what_is_outside() -> None:
    prompt = draft_user_prompt(DraftBrief(title="Any course", description="Anything."))
    assert prompt.startswith(capabilities_text())
    assert "out_of_scope" in DRAFT_SYSTEM_PROMPT
