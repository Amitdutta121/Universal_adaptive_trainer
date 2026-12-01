"""bp3: ``direct`` blueprint generation (ADR-086).

A spec with a ``blueprint_id`` is generated from that blueprint's composed draft model and
checked by the four-stage validator inside the retry loop; the stored row carries
``blueprint_id``. The model is faked; cross-checks run code on the real local executor.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from llm_fakes import SequencedDraftClient
from sqlalchemy.orm import Session
from test_figure_styles import figure_course

from app.assessment.blueprints import compose_draft_model, get_blueprint
from app.domain.enums import Difficulty, QuestionStatus, QuestionType
from app.errors import InvalidQuestionSpecError
from app.generation.prompts import build_prompt
from app.generation.service import GenerationService
from app.generation.spec import build_question_spec

TRACE = "values = [1, 2, 3]\ntotal = 0\nfor v in values:\n    total += v * v\nprint(total)\n"


@pytest.fixture
def env(session: Session) -> SimpleNamespace:
    return figure_course(session, subject="custom", name="Course", question_types=[])


def _draft(env: SimpleNamespace, blueprint_id: str, **fields):
    model = compose_draft_model(get_blueprint(blueprint_id))
    return model(topic_id=env.topic.id, subtopic_ids=[env.subtopic.id], **fields)


def _generate(session: Session, env: SimpleNamespace, blueprint_id: str, client):
    return GenerationService(session, client=client).generate_for_chunks(
        curriculum_version_id=env.version.id,
        blueprint_id=blueprint_id,
        difficulty=Difficulty.MEDIUM,
        source_chunk_ids=[env.chunk_id],
    )


def _trace_mcq(env: SimpleNamespace, correct: int):
    return _draft(
        env,
        "code_trace_mcq",
        prompt="What does the program print?",
        stimulus={"kind": "code", "language": "python", "source": TRACE},
        options=["6", "14", "36"],
        correct_option_index=correct,
        explanation="It adds the squares 1, 4 and 9.",
    )


def test_code_trace_mcq_wrong_key_is_retried_with_stdout_evidence_then_stored(
    session: Session, env: SimpleNamespace
) -> None:
    client = SequencedDraftClient(drafts=[_trace_mcq(env, 0), _trace_mcq(env, 1)])

    rows = _generate(session, env, "code_trace_mcq", client)

    assert len(rows) == 1
    row = rows[0]
    assert row.blueprint_id == "code_trace_mcq"
    assert row.question_type is QuestionType.MULTIPLE_CHOICE
    assert row.status is QuestionStatus.VALIDATION_PASSED
    first, second = row.generation_attempts
    failed = {check.name: check for check in first.failed_checks}
    # The key is a distractor's text and the printed output is now a "distractor": both fail.
    assert set(failed) == {"code_trace_key_verified", "code_trace_no_distractor_collision"}
    assert "the code prints '14'" in failed["code_trace_key_verified"].evidence
    assert second.usable
    # The correction the model saw quotes the executor's stdout.
    retry_prompt = client.generation_calls[1]["prompt"]
    assert "the code prints '14'" in retry_prompt
    # The key survived the deterministic shuffle and is the printed output.
    content = row.content
    assert content["options"][content["correct_option_index"]] == "14"
    assert content["stimulus"]["source"] == TRACE
    assert row.reference_solution == "14"
    passed = {check.name for check in row.validation_report.checks if check.passed}
    assert {
        "allowed_blueprint",
        "code_trace_key_verified",
        "code_trace_no_distractor_collision",
        "gradable",
    } <= passed


def test_table_numeric_validates_the_table_and_its_calculation(
    session: Session, env: SimpleNamespace
) -> None:
    draft = _draft(
        env,
        "table_numeric",
        prompt="How many requests were served in total across the listed hours?",
        stimulus={
            "kind": "table",
            "columns": ["hour", "requests"],
            "rows": [["first", "12"], ["second", "30"], ["third", "18"]],
            "alt": "Requests per hour: first 12, second 30, third 18.",
        },
        value=60,
        unit="",
        calculation="12 + 30 + 18",
        explanation="Add the three hourly counts.",
    )
    client = SequencedDraftClient(drafts=[draft])

    row = _generate(session, env, "table_numeric", client)[0]

    assert row.blueprint_id == "table_numeric"
    assert row.question_type is QuestionType.NUMERIC_RESPONSE
    assert row.status is QuestionStatus.VALIDATION_PASSED
    assert len(row.generation_attempts) == 1
    checks = {check.name: check.passed for check in row.validation_report.checks}
    assert checks["stimulus_table_valid"] is True
    assert checks["numeric_value_matches_calculation"] is True
    assert checks["numeric_value_not_in_prompt"] is True
    assert row.content["stimulus"]["rows"][1] == ["second", "30"]
    assert row.reference_solution == "60"


def test_a_wrong_calculation_is_sent_back_with_the_computed_value(
    session: Session, env: SimpleNamespace
) -> None:
    table = {
        "kind": "table",
        "columns": ["item", "size"],
        "rows": [["a", "4"], ["b", "6"]],
        "alt": "Sizes: a is 4, b is 6.",
    }
    common = {"prompt": "What is the combined size of the items?", "stimulus": table,
              "unit": "", "explanation": "Add the sizes."}  # fmt: skip
    wrong = _draft(env, "table_numeric", value=11, calculation="4 + 6", **common)
    right = _draft(env, "table_numeric", value=10, calculation="4 + 6", **common)
    client = SequencedDraftClient(drafts=[wrong, right])

    row = _generate(session, env, "table_numeric", client)[0]

    assert row.status is QuestionStatus.VALIDATION_PASSED
    evidence = row.generation_attempts[0].failed_checks[0].evidence
    assert "value is 11 but calculation 4 + 6 gives 10" in evidence


def test_multi_select_shuffle_keeps_the_key_and_relabels_the_explanation(
    session: Session, env: SimpleNamespace
) -> None:
    options = ["list", "tuple", "dict", "str"]
    draft = _draft(
        env,
        "text_multi_select",
        prompt="Which of these built-in Python types are mutable?",
        options=options,
        correct_option_indices=[0, 2],
        explanation="Option A and option C can change in place; (B) and (D) cannot.",
    )
    client = SequencedDraftClient(drafts=[draft])

    row = _generate(session, env, "text_multi_select", client)[0]

    assert row.blueprint_id == "text_multi_select"
    content = row.content
    assert sorted(content["options"]) == sorted(options)
    assert content["options"] != options  # this prompt's seeded order is not the identity
    keyed = {content["options"][i] for i in content["correct_option_indices"]}
    assert keyed == {"list", "dict"}
    letter = {text: chr(ord("A") + i) for i, text in enumerate(content["options"])}
    assert content["explanation"] == (
        f"Option {letter['list']} and option {letter['dict']} can change in place; "
        f"({letter['tuple']}) and ({letter['str']}) cannot."
    )


@pytest.mark.parametrize("difficulty", [Difficulty.MEDIUM, Difficulty.HARD])
def test_a_round_spec_with_a_direct_blueprint_is_generated_and_stamped(
    session: Session, env: SimpleNamespace, difficulty: Difficulty
) -> None:
    # The path rounds take once a style supplies blueprint_id (bp4); a hard cell asks twice.
    spec = build_question_spec(
        session,
        curriculum_version_id=env.version.id,
        difficulty=difficulty,
        source_chunk_ids=[env.chunk_id],
        target_subtopic_id=env.subtopic.id,
        blueprint_id="code_trace_mcq",
    )
    client = SequencedDraftClient(drafts=[_trace_mcq(env, 1)], difficulty=difficulty)

    row = GenerationService(session, client=client).generate_round_question(
        spec, version=env.version, round_id=None
    )

    assert row is not None and row.blueprint_id == "code_trace_mcq"
    assert row.target_subtopic_id == env.subtopic.id
    assert row.status is QuestionStatus.VALIDATION_PASSED
    assert row.content["options"][row.content["correct_option_index"]] == "14"


def test_the_blueprint_prompt_carries_its_rules_and_no_answer_check() -> None:
    spec = SimpleNamespace(
        blueprint_id="code_trace_mcq",
        difficulty=Difficulty.EASY,
        question_type=QuestionType.MULTIPLE_CHOICE,
    )
    _system, user = build_prompt(spec, section_text="text", citation="c", taxonomy="t")

    blueprint = get_blueprint("code_trace_mcq")
    assert f'"{blueprint.label}" (code_trace_mcq)' in user
    assert blueprint.rules in user
    assert blueprint.verified_by in user
    assert "answer_check" not in user


def test_a_blueprint_spec_derives_its_type_and_refuses_unknown_blueprints(
    session: Session, env: SimpleNamespace
) -> None:
    spec = build_question_spec(
        session,
        curriculum_version_id=env.version.id,
        difficulty=Difficulty.EASY,
        source_chunk_ids=[env.chunk_id],
        blueprint_id="prog_table_numeric",
    )
    assert spec.question_type is QuestionType.NUMERIC_RESPONSE
    assert spec.stored()["blueprint_id"] == "prog_table_numeric"

    with pytest.raises(InvalidQuestionSpecError):
        build_question_spec(
            session,
            curriculum_version_id=env.version.id,
            difficulty=Difficulty.EASY,
            source_chunk_ids=[env.chunk_id],
            blueprint_id="no_such_blueprint",
        )


def test_the_legacy_answer_check_plumbing_is_gone() -> None:
    import app.generation.attempts as attempts
    import app.generation.prompts as prompts
    import app.generation.schemas as schemas
    from app.question_types.numeric_response import NumericResponseDraft

    assert not hasattr(schemas, "ANSWER_CHECK_DESCRIPTION")
    assert not hasattr(prompts, "answer_check_instruction")
    assert not hasattr(attempts, "disproved_key")
    assert "answer_check" not in schemas.MultipleChoiceDraft.model_fields
    assert "answer_check" not in schemas.TrueFalseDraft.model_fields
    assert "answer_check" not in NumericResponseDraft.model_fields
