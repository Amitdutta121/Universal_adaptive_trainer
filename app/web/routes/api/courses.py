"""Course endpoints: the list a professor picks from after login, and creating one.

A course is the workspace books and taxonomies are created in; every other
professor screen works inside one, naming it with the ``X-Course-Id`` header
(see :mod:`app.web.routes.api.deps`). There is no delete yet: a course owns
books and taxonomies, and what removing one should do to them is undecided.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from app.assessment import catalog
from app.assessment.blueprints import BLUEPRINTS, BLUEPRINTS_BY_ID, offerable_blueprints
from app.courses.overview import SETUP_STEPS, build_overview
from app.errors import DomainRuleError
from app.generation.rounds import TYPE_WEIGHT_DEFAULT
from app.persistence.models import CourseRow
from app.persistence.repositories import CourseRepository
from app.styles.library import course_styles, get_library
from app.subjects.profile import CODE_TYPES
from app.web.routes.api.deps import CurrentUser, DbSession
from app.web.routes.api.schemas import (
    ActivityEventOut,
    AssessmentCatalogResponse,
    BlueprintGroupOut,
    BlueprintOut,
    CapabilityOut,
    CourseCreate,
    CourseListResponse,
    CourseOut,
    CourseProgressOut,
    CoursesOverviewResponse,
    CourseUpdate,
    MostMissedOut,
    QuestionTypeGroupOut,
    QuestionTypeOut,
    SetupStepOut,
    SubjectPresetOut,
)

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("", response_model=CourseListResponse)
def list_courses(session: DbSession, user: CurrentUser) -> CourseListResponse:
    """The professor's own courses, newest first, with what has been built in each."""
    repo = CourseRepository(session)
    counts = repo.content_counts()
    return CourseListResponse(
        courses=[
            CourseOut.from_row(row, counts.get(row.id, (0, 0, 0)))
            for row in repo.list_all(owner_id=user.id)
        ]
    )


# Declared before "/{course_id}" so the literal path is not parsed as an id.
@router.get("/overview", response_model=CoursesOverviewResponse)
def courses_overview(session: DbSession, user: CurrentUser) -> CoursesOverviewResponse:
    """The course list's dashboard: each of the professor's courses, and recent activity."""
    overview = build_overview(session, owner_id=user.id)
    return CoursesOverviewResponse(
        courses=[
            CourseProgressOut(
                course=CourseOut.from_row(
                    p.course, (p.book_count, p.curriculum_version_count, p.question_count)
                ),
                owner_email=p.owner_email,
                owned_by_you=p.course.owner_id == user.id,
                proposed_curriculum_count=p.proposed_curriculum_count,
                approved_question_count=p.approved_question_count,
                awaiting_review_count=p.awaiting_review_count,
                question_set_count=p.question_set_count,
                student_count=p.student_count,
                coverage=p.coverage,
                avg_mastery=p.avg_mastery,
                most_missed=MostMissedOut(**vars(p.most_missed)) if p.most_missed else None,
                setup=[SetupStepOut(key=key, done=p.setup[key]) for key in SETUP_STEPS],
            )
            for p in overview.courses
        ],
        activity=[ActivityEventOut(**vars(event)) for event in overview.activity],
    )


@router.get("/catalog", response_model=AssessmentCatalogResponse)
def assessment_catalog() -> AssessmentCatalogResponse:
    """Subjects, question types and capabilities, for choosing what a new course assesses."""
    return AssessmentCatalogResponse(
        capabilities=[
            CapabilityOut(**vars(item), built=item.built) for item in catalog.CAPABILITIES
        ],
        question_types=[
            QuestionTypeOut(
                id=spec.id,
                label=spec.label,
                widget=spec.widget,
                group=spec.group,
                graded_by=list(spec.graded_by),
                also_needs=list(spec.also_needs),
                offerable=catalog.is_offerable(spec.id),
                ai_graded=all(
                    not catalog.CAPABILITIES_BY_ID[cap].deterministic for cap in spec.graded_by
                ),
            )
            for spec in catalog.QUESTION_TYPES
        ],
        groups=[
            QuestionTypeGroupOut(id=key, title=title, hint=hint)
            for key, (title, hint) in catalog.GROUPS.items()
        ],
        subjects=[
            SubjectPresetOut(
                id=preset.id,
                label=preset.label,
                description=preset.description,
                default_types=catalog.default_types_for(preset.id),
                ready=bool(get_library(preset.id)),
                coming_soon_types=[
                    type_id for type_id in preset.default_types if not catalog.is_offerable(type_id)
                ],
                primary_groups=list(preset.primary_groups),
                examples={
                    spec.id: catalog.example_for(preset.id, spec.id)
                    for spec in catalog.QUESTION_TYPES
                },
            )
            for preset in catalog.SUBJECTS
        ],
        blueprint_groups=_blueprint_groups(),
    )


#: Headings of the blueprint catalog (ADR-086), in the order a new course shows them.
BLUEPRINT_GROUPS: dict[str, tuple[str, str]] = {
    "quick": ("Quick checks", "Fast to answer, marked instantly."),
    "code": ("Code", "Marked by running the code."),
    "maths": ("Numbers and maths", "Marked by checking the value or the formula."),
    "visual": ("Diagrams, charts and tables", "Read a visual, then answer."),
    "programmatic": ("Computed variants", "A program writes fresh copies with computed keys."),
}


def _blueprint_groups() -> list[BlueprintGroupOut]:
    offerable = {blueprint.id for blueprint in offerable_blueprints()}
    return [
        BlueprintGroupOut(
            id=group,
            title=title,
            hint=hint,
            blueprints=[
                BlueprintOut(
                    id=bp.id,
                    label=bp.label,
                    group=bp.group,
                    stimulus=bp.stimulus,
                    response=bp.response,
                    mode=bp.mode,
                    when_to_use=bp.when_to_use,
                    verified_by=bp.verified_by,
                    offerable=bp.id in offerable,
                )
                for bp in BLUEPRINTS
                if bp.group == group
            ],
        )
        for group, (title, hint) in BLUEPRINT_GROUPS.items()
    ]


def _chosen_blueprints(
    requested: list[str] | None, subject: str, question_types: list[str]
) -> list[str]:
    """The blueprints a new course enables; else the named ones, refusing an empty list or any
    that is unknown or not offerable here.

    None named: every offerable one, except the Python ``code`` group for a preset subject
    that is not about code (physics, biology) and whose chosen types run none, so such a
    course's generator and judges are never told about Python. A custom subject (how a new
    CS course is made) and the code presets get every one.
    """
    offerable = [blueprint.id for blueprint in offerable_blueprints()]
    if requested is None:
        preset = catalog.SUBJECTS_BY_ID[subject]
        runs_code = (
            subject == "custom"
            or "code" in preset.primary_groups
            or any(type_id in CODE_TYPES for type_id in question_types)
        )
        return [
            blueprint_id
            for blueprint_id in offerable
            if runs_code or BLUEPRINTS_BY_ID[blueprint_id].group != "code"
        ]
    chosen = list(dict.fromkeys(requested))
    refused = [blueprint_id for blueprint_id in chosen if blueprint_id not in offerable]
    if refused:
        raise DomainRuleError(
            "Some question blueprints cannot be used.",
            detail=f"Not available: {', '.join(refused)}.",
        )
    if not chosen:
        raise DomainRuleError("A course needs at least one question blueprint.")
    return chosen


def _chosen_types(body: CourseCreate) -> tuple[str, list[str]]:
    """The subject and question types to store, refusing anything that cannot be generated."""
    subject = body.subject or catalog.LEGACY_SUBJECT
    if subject not in catalog.SUBJECTS_BY_ID:
        raise DomainRuleError(f"Unknown subject {subject!r}.")
    if body.question_types is None:
        return subject, catalog.default_types_for(subject)
    return subject, _offerable(body.question_types)


def _offerable(question_types: list[str]) -> list[str]:
    """The types as stored, refusing an empty list or any type that cannot be generated."""
    chosen = list(dict.fromkeys(question_types))
    refused = [type_id for type_id in chosen if not catalog.is_offerable(type_id)]
    if refused:
        raise DomainRuleError(
            "Some question types cannot be used yet.",
            detail=f"Not available: {', '.join(refused)}.",
        )
    if not chosen:
        raise DomainRuleError("A course needs at least one question type.")
    return chosen


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(session: DbSession, user: CurrentUser, body: CourseCreate) -> CourseOut:
    """Create an empty course owned by the professor creating it.

    The professor picks a subject and question types; the capabilities are worked out from the
    types and stored with them (ADR-054). A new course enables every question blueprint this
    install can offer (ADR-086), or the ``allowed_blueprints`` named; its styles are designed
    on those.
    """
    subject, types = _chosen_types(body)
    blueprints = _chosen_blueprints(body.allowed_blueprints, subject, types)
    course = CourseRepository(session).add(
        CourseRow(
            name=body.name,
            description=body.description or None,
            owner_id=user.id,
            subject=subject,
            question_types=types,
            capabilities=catalog.capabilities_for(types),
            allowed_blueprints=blueprints,
        )
    )
    session.commit()
    return CourseOut.from_row(course)


@router.get("/{course_id}", response_model=CourseOut)
def get_course(session: DbSession, user: CurrentUser, course_id: int) -> CourseOut:
    repo = CourseRepository(session)
    course = repo.get_owned(course_id, user.id)
    return CourseOut.from_row(course, repo.content_counts().get(course_id, (0, 0, 0)))


@router.patch("/{course_id}", response_model=CourseOut)
def update_course(
    session: DbSession, user: CurrentUser, course_id: int, body: CourseUpdate
) -> CourseOut:
    """Rename a course, change its description, its subject, the question types it allows, or
    whether its new questions may carry figures."""
    return change_course(session, user.id, course_id, body)


def change_course(
    session: Session, owner_id: uuid.UUID, course_id: int, body: CourseUpdate
) -> CourseOut:
    """Apply a :class:`CourseUpdate` to a course the professor owns (the route and the agent).

    Raises:
        DomainRuleError: an unknown subject, a subject change once the course has questions or
            styles of its own, or question types that cannot be used.
    """
    repo = CourseRepository(session)
    course = repo.get_owned(course_id, owner_id)
    if body.name is not None and body.name.strip():
        course.name = body.name.strip()
    if body.description is not None:
        course.description = body.description.strip() or None
    if body.subject is not None and body.subject != (course.subject or catalog.LEGACY_SUBJECT):
        if body.subject not in catalog.SUBJECTS_BY_ID:
            raise DomainRuleError(f"Unknown subject {body.subject!r}.")
        questions = repo.content_counts().get(course_id, (0, 0, 0))[2]
        if questions or course_styles(session, course_id):
            raise DomainRuleError(
                "The subject can only change before the course has questions or styles.",
                detail="Questions, styles and what the judges learn are stored per subject.",
            )
        course.subject = body.subject
        if body.question_types is None:
            course.question_types = catalog.default_types_for(body.subject)
            course.capabilities = catalog.capabilities_for(course.question_types)
    if body.question_types is not None:
        course.question_types = _offerable(body.question_types)
        course.capabilities = catalog.capabilities_for(course.question_types)
    if body.figures_enabled is not None:
        course.figures_enabled = body.figures_enabled
    if body.question_type_weights is not None:
        unknown = sorted(set(body.question_type_weights) - set(catalog.TYPES_BY_ID))
        if unknown:
            raise DomainRuleError(
                "The question-type mix names unknown question types.",
                detail=f"Unknown types: {', '.join(unknown)}.",
            )
        # Only off-middle values are stored, so the middle stays the default for new types.
        course.question_type_weights = {
            type_id: weight
            for type_id, weight in body.question_type_weights.items()
            if weight != TYPE_WEIGHT_DEFAULT
        } or None
    session.commit()
    return CourseOut.from_row(course, repo.content_counts().get(course_id, (0, 0, 0)))
