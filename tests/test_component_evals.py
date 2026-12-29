"""The component evals' scoring, case files and wiring, without any model call."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from llm_fakes import as_live, verdict_for
from pydantic import BaseModel

from scripts import eval_curriculum_draft as curriculum
from scripts import eval_judges as judges
from scripts import eval_question_generation as generation
from scripts import eval_tutorials as tutorials
from scripts.eval_common import load_cases, seed_course

# -- check() of each eval ----------------------------------------------------------------------


def _taxonomy(**topics: list[str]) -> Any:
    from app.curriculum.taxonomy_schema import TaxonomyDocument

    return TaxonomyDocument.model_validate(
        {"schema_version": "1", "label": "L",
         "topics": [{"name": t, "subtopics": [{"name": s} for s in subs]}
                    for t, subs in topics.items()]}
    )  # fmt: skip


def test_curriculum_check_reports_each_kind_of_miss() -> None:
    document = _taxonomy(Loops=["For loops", "While loops"], Unity=["Projects"])
    problems = curriculum.check(
        document,
        [],
        {"topics": [3, 4], "subtopics": [3, 3], "covers": ["function"], "excludes": ["unity"],
         "out_of_scope": ["demo"], "keeps": ["nested"], "drops": ["^projects$"]},
    )  # fmt: skip
    assert problems == [
        "2 topics (wanted 3-4)",
        "does not cover 'function'",
        "includes excluded 'unity'",
        "'demo' not listed as out of scope",
        "revision lost 'nested'",
        "revision kept '^projects$'",
    ]
    assert curriculum.check(_taxonomy(Loops=["For", "While"]), ["demos"],
                            {"covers": ["while"], "out_of_scope": ["demo"]}) == []  # fmt: skip


COURSE = SimpleNamespace(topics={"Loops": 1, "Lists": 2}, subtopics={"for": 10, "while": 11})


def test_generation_check_reports_each_kind_of_miss() -> None:
    case = {"topic": "Loops", "subtopic": "for", "max_attempts": 2}
    outcome = {"stored": True, "validation_passed": False, "failed_checks": ["runs"],
               "attempts": 3, "topic_id": 2, "subtopic_ids": [11], "gate": "reject"}  # fmt: skip
    assert generation.check(outcome, case, COURSE) == [
        "deterministic checks failed: runs",
        "3 attempts (max 2)",
        "filed under topic 2, gold is 'Loops'",
        "subtopics [11] miss gold 'for'",
        "judges said reject",
    ]
    good = {**outcome, "validation_passed": True, "attempts": 1, "topic_id": 1,
            "subtopic_ids": [10], "gate": "needs_review"}  # fmt: skip
    assert generation.check(good, case, COURSE) == []
    assert generation.check({"stored": False}, case, COURSE) == ["no question was stored"]


def test_judge_check_and_agreement() -> None:
    gold = {"issues": "fail", "subtopic": "pass", "difficulty": "fail"}
    assert judges.check({"issues": True, "subtopic": None}, gold) == [
        "issues: judge said pass, gold is fail",
        "subtopic: judge gave no answer",
    ]
    results = [
        {"id": "a", "gold": {"issues": "fail"}, "verdicts": {"issues": False}},  # caught
        {"id": "b", "gold": {"issues": "fail"}, "verdicts": {"issues": True}},  # missed
        {"id": "c", "gold": {"issues": "pass"}, "verdicts": {"issues": True}},  # clean, passed
        {"id": "d", "gold": {"issues": "pass"}, "verdicts": {"issues": False}},  # false flag
    ]
    assert judges.agreement(results, "issues") == {
        "n": 4, "recall": 0.5, "specificity": 0.5, "accuracy": 0.5, "kappa": 0.0,
    }  # fmt: skip
    assert judges.agreement(results, "difficulty") is None
    repeated = [{"id": "a#1", "verdicts": {"issues": True}},
                {"id": "a#2", "verdicts": {"issues": False}},
                {"id": "b#1", "verdicts": {"issues": True}},
                {"id": "b#2", "verdicts": {"issues": True}}]  # fmt: skip
    assert judges.flip_rate(repeated, "issues") == 0.5


def test_tutorial_check_reports_each_kind_of_miss() -> None:
    block = {"status": "draft", "error": None, "text": "range(3) gives 3", "attempts": 3}
    assert tutorials.check(block, {"mentions": ["stops before"], "excludes": ["gives 3"]}) == [
        "does not mention 'stops before'",
        "says 'gives 3'",
        "3 attempts (max 2)",
    ]
    failed = {"status": "failed", "error": "bad mermaid", "text": "", "attempts": 3}
    assert tutorials.check(failed, {}) == ["block failed: bad mermaid"]


def test_counting_client_waits_out_a_rate_limit_but_not_other_errors(monkeypatch) -> None:
    from app.errors import LLMRequestError
    from scripts import eval_common

    monkeypatch.setattr(eval_common.time, "sleep", lambda _s: None)
    replies: list[Any] = [LLMRequestError("The LLM provider returned HTTP 429."), "ok"]

    class Flaky:
        description = "fake/flaky"

        def complete_structured(self, **_: Any) -> Any:
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply

    client = eval_common.CountingClient(Flaky())
    assert client.complete_structured(system="", prompt="", response_model=BaseModel) == "ok"
    replies[:] = [LLMRequestError("The LLM provider returned HTTP 401.")]
    with pytest.raises(LLMRequestError):
        client.complete_structured(system="", prompt="", response_model=BaseModel)


# -- case files --------------------------------------------------------------------------------


def _course_names(data: dict[str, Any]) -> tuple[set[str], dict[str, str]]:
    sections = set(data["course"]["material"]["sections"])
    owner = {s["name"]: t["name"] for t in data["course"]["taxonomy"]["topics"]
             for s in t["subtopics"]}  # fmt: skip
    return sections, owner


def _unique_ids(cases: list[dict[str, Any]]) -> None:
    assert len({c["id"] for c in cases}) == len(cases)


def test_curriculum_cases_are_valid_briefs() -> None:
    from app.curriculum.drafting import DraftBrief
    from app.curriculum.taxonomy_schema import TaxonomyDocument

    cases = load_cases(curriculum.CASES)["cases"]
    _unique_ids(cases)
    for case in cases:
        DraftBrief.model_validate(case["brief"])
        if "current" in case:
            TaxonomyDocument.model_validate({"schema_version": "1", **case["current"]})
            assert case["change"]


def test_generation_cases_name_real_sections_subtopics_and_types() -> None:
    import app.generation  # noqa: F401  (app.question_types imports it first)
    from app.question_types import implemented_types

    data = load_cases(generation.CASES)
    _unique_ids(data["cases"])
    sections, owner = _course_names(data)
    built = {t.value for t in implemented_types()}
    for case in data["cases"]:
        assert case["section"] in sections, case["id"]
        assert owner[case["subtopic"]] == case["topic"], case["id"]
        assert case["question_type"] in built, case["id"]


def test_judge_cases_label_only_known_metrics_and_name_real_subtopics() -> None:
    from app.domain.enums import JudgeMetricId

    data = load_cases(judges.CASES)
    _unique_ids(data["cases"])
    sections, owner = _course_names(data)
    known = {m.value for m in JudgeMetricId}
    for case in data["cases"]:
        assert case["section"] in sections, case["id"]
        assert set(case["gold"]) <= known and set(case["gold"].values()) <= {"pass", "fail"}
        for name in case["claims"]["subtopics"]:
            assert owner[name] == case["claims"]["topic"], case["id"]
        if case["category"] == "clean":
            assert set(case["gold"].values()) == {"pass"}, case["id"]


def test_tutorial_cases_name_real_recipes_and_levels() -> None:
    from app.tutorials.generator import get_recipe

    data = load_cases(tutorials.CASES)
    _unique_ids(data["cases"])
    sections, owner = _course_names(data)
    for case in data["cases"]:
        recipe = get_recipe("intro_python", case["recipe"])
        assert case.get("level", "worked") in {lvl.value for lvl in recipe.guidance_levels}
        assert set(case["sections"]) <= sections and case["subtopic"] in owner, case["id"]


# -- wiring through the real services, with fake clients ---------------------------------------


@pytest.fixture
def course(settings: Any, session: Any) -> Any:
    data = load_cases(judges.CASES)
    return seed_course(session, data["course"]["material"], data["course"]["taxonomy"])


class AgreeingJudge:
    """Every judge agrees with what the question claims."""

    description = "fake/judge"

    def __init__(self, course: Any, topic: str, subtopic: str) -> None:
        self.ids = (course.topics[topic], [course.subtopics[subtopic]])

    def complete_structured(self, *, system, prompt, response_model, history=()):
        return verdict_for(response_model, *self.ids)


def test_judge_eval_runs_a_gold_case_through_the_real_judge(course: Any, session: Any,
                                                            monkeypatch) -> None:  # fmt: skip
    from app.evaluation.service import PedagogicalJudge

    monkeypatch.setenv("JUDGE_METRICS_ENABLED", "issues,subtopic,difficulty")
    from app.config import get_settings

    get_settings.cache_clear()
    case = next(c for c in load_cases(judges.CASES)["cases"] if c["id"] == "wrong_key_mc")
    client = AgreeingJudge(course, "Variables and expressions", "Arithmetic operators")
    result = judges.run_case(case, course, PedagogicalJudge(session, client=client))
    assert result["verdicts"] == {"issues": True, "subtopic": True, "difficulty": True}
    assert result["problems"] == ["issues: judge said pass, gold is fail"]


class FakeGenerator:
    """Writes one multiple-choice question filed under ``subtopic``; judges agree."""

    description = "fake/generator"

    def __init__(self, course: Any, topic: str, subtopic: str) -> None:
        self.ids = (course.topics[topic], [course.subtopics[subtopic]])
        self.total = 0

    def complete_structured(self, *, system, prompt, response_model, history=()):
        from app.generation.schemas import MultipleChoiceDraft

        self.total += 1
        if issubclass(response_model, MultipleChoiceDraft):
            return as_live(MultipleChoiceDraft(
                topic_id=self.ids[0], subtopic_ids=self.ids[1],
                prompt="What is 7 // 2?", options=["3", "3.5", "4", "2"],
                correct_option_index=0, explanation="Floor division rounds down to 3.",
            ))  # fmt: skip
        return verdict_for(response_model, *self.ids)


def test_generation_eval_runs_a_case_through_the_real_pipeline(course: Any) -> None:
    case = next(
        c for c in load_cases(generation.CASES)["cases"] if c["id"] == "arithmetic_mc_easy"
    )
    fake = FakeGenerator(course, "Variables and expressions", "Arithmetic operators")
    result = generation.run_case(case, course, fake, fake)
    assert result["stored"] and result["attempts"] == 1
    assert result["gold_subtopic_hit"] and result["problems"] == []
    misfiled = FakeGenerator(course, "Strings", "String methods")
    result = generation.run_case(case, course, misfiled, misfiled)
    assert any("miss gold" in p for p in result["problems"])


class FakeTutor:
    description = "fake/tutor"

    def __init__(self, reply: dict[str, Any]) -> None:
        self.reply = reply
        self.total = 0

    def complete_structured(self, *, system, prompt, response_model: type[BaseModel],
                            history=()):  # fmt: skip
        self.total += 1
        assert "Floor division" not in prompt  # only the pinned section is given
        return as_live(response_model.model_validate(self.reply))


def test_tutorial_eval_runs_a_case_through_the_real_writer(course: Any) -> None:
    case = next(
        c for c in load_cases(tutorials.CASES)["cases"] if c["id"] == "range_misconception_worked"
    )
    tutor = FakeTutor({"markdown": "**range(3) includes 3.** It stops before 3: 0, 1, 2."})
    result = tutorials.run_case(case, course, tutor)
    assert result["status"] == "draft" and result["attempts"] == 1
    assert result["problems"] == []
