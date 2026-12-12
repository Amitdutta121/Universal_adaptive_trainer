"""Judge eval: on hand-labelled questions with known defects, do the metric judges flag the bad
ones and pass the good ones?

**Spends API: the ``judges`` role's model, one call per enabled metric per question (retried
on a malformed reply); with all three metrics on the whole set, well under a dollar.**
Nothing touches ``data/adaptive_trainer.db``.

    python -m scripts.eval_judges                               # the metrics enabled in config
    python -m scripts.eval_judges --metrics issues,subtopic,difficulty --repeat 3

Cases live in ``tests/fixtures/judge_gold_cases.yaml``: questions written by hand against the
shared eval course, each with what it claims (topic, subtopic, difficulty) and a ``gold``
label per metric -- ``pass`` or ``fail`` -- for the metrics where the right answer is not a
matter of taste. ``scripts/replay_judges.py`` measures the same judges against the professor's
stored reviews; this one needs no review history and has defects whose answer is known.

Per metric it reports recall (defects flagged), specificity (good questions passed), accuracy
and Cohen's kappa; with ``--repeat`` also how often a verdict flips between runs.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from scripts.eval_common import (
    FIXTURES,
    CountingClient,
    Course,
    fresh_database,
    load_cases,
    report,
    run_all,
    seed_course,
)

CASES = FIXTURES / "judge_gold_cases.yaml"


def question_of(case: dict[str, Any], course: Course) -> Any:
    """The case's question as the judges receive it from the generation path."""
    from app.domain.enums import Difficulty, QuestionType
    from app.domain.questions import Question
    from app.generation.schemas import scoring_kind_for

    question_type = QuestionType(case["question_type"])
    topic_id = course.topics[case["claims"]["topic"]]
    subtopic_ids = [course.subtopics[name] for name in case["claims"]["subtopics"]]
    chunk_id = course.chunks[case["section"]]
    return Question(
        curriculum_version_id=course.version_id,
        topic_id=topic_id,
        subtopic_ids=subtopic_ids,
        kind=scoring_kind_for(question_type),
        question_type=question_type,
        difficulty=Difficulty(case["claims"]["difficulty"]),
        prompt=case["content"]["prompt"],
        spec={"source_chunk_ids": [chunk_id]},
        content={**case["content"], "topic_id": topic_id, "subtopic_ids": subtopic_ids,
                 "sources": [{"chunk_id": chunk_id}]},
    )  # fmt: skip


def check(verdicts: dict[str, bool | None], gold: dict[str, str]) -> list[str]:
    """Why the judges' ``verdicts`` (metric -> passed, ``None`` = no answer) disagree with
    ``gold`` (metric -> ``pass``/``fail``). Metrics that did not run are not checked."""
    problems = []
    for metric, label in gold.items():
        if metric not in verdicts:
            continue
        passed = verdicts[metric]
        if passed is None:
            problems.append(f"{metric}: judge gave no answer")
        elif passed != (label == "pass"):
            problems.append(f"{metric}: judge said {'pass' if passed else 'fail'}, gold is {label}")
    return problems


def run_case(case: dict[str, Any], course: Course, judge: Any) -> dict[str, Any]:
    evaluation = judge.evaluate(question_of(case, course))
    verdicts = {m.metric.value: m.passed for m in evaluation.metrics}
    return {
        "problems": check(verdicts, case["gold"]),
        "gold": case["gold"],
        "verdicts": verdicts,
        "rationales": {m.metric.value: m.rationale for m in evaluation.metrics},
    }


def agreement(results: list[dict[str, Any]], metric: str) -> dict[str, Any] | None:
    """Recall, specificity, accuracy and Cohen's kappa of one metric against gold.

    "Positive" is a defect: gold ``fail``. A judge with no answer counts as a pass, which is
    what the product does with it (the question goes to the professor unflagged).
    """
    pairs = [
        (r["gold"][metric] == "fail", r["verdicts"][metric] is False)
        for r in results
        if metric in r.get("gold", {}) and metric in r.get("verdicts", {})
    ]
    if not pairs:
        return None
    tp = sum(g and j for g, j in pairs)
    tn = sum(not g and not j for g, j in pairs)
    fp = sum(not g and j for g, j in pairs)
    fn = sum(g and not j for g, j in pairs)
    n = len(pairs)
    observed = (tp + tn) / n
    expected = ((tp + fn) * (tp + fp) + (tn + fp) * (tn + fn)) / (n * n)
    kappa = (observed - expected) / (1 - expected) if expected < 1 else 1.0
    return {
        "n": n,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "specificity": round(tn / (tn + fp), 3) if tn + fp else None,
        "accuracy": round(observed, 3),
        "kappa": round(kappa, 3),
    }


def flip_rate(results: list[dict[str, Any]], metric: str) -> float | None:
    """Share of cases whose verdict on ``metric`` differs between repeated runs."""
    by_case: dict[str, set[Any]] = {}
    for r in results:
        if metric in r.get("verdicts", {}):
            by_case.setdefault(r["id"].split("#")[0], set()).add(r["verdicts"][metric])
    repeated = list(by_case.values())
    if not repeated:
        return None
    return round(sum(len(v) > 1 for v in repeated) / len(repeated), 3)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", action="append", help="run only these case ids")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--metrics", help="override JUDGE_METRICS_ENABLED, e.g. issues,subtopic")
    parser.add_argument("--repeat", type=int, default=1, help="runs per case (verdict stability)")
    parser.add_argument("--out", type=Path, default=Path("data/eval_judges.json"))
    args = parser.parse_args()

    if args.metrics:
        os.environ["JUDGE_METRICS_ENABLED"] = args.metrics
    data = load_cases(args.cases, args.case)
    cases = [
        {**case, "id": case["id"] if args.repeat == 1 else f"{case['id']}#{n}"}
        for case in data["cases"]
        for n in range(1, args.repeat + 1)
    ]
    with fresh_database():
        from app.config import get_settings
        from app.evaluation.service import PedagogicalJudge
        from app.llm import get_structured_client
        from app.persistence.database import get_session_factory
        from app.settings_store import ModelRole, settings_for

        settings = get_settings()
        client = CountingClient(
            get_structured_client(role=ModelRole.JUDGES, temperature=settings.judge_temperature)
        )
        with get_session_factory()() as session:
            course = seed_course(session, data["course"]["material"], data["course"]["taxonomy"])
            judge = PedagogicalJudge(session, client=client)
            header = {
                "judges_model": settings_for(ModelRole.JUDGES).llm_model,
                "temperature": settings.judge_temperature,
                "metrics": settings.judge_metrics_enabled,
            }
            print(f"{header}  ({len(cases)} runs)", flush=True)
            results = run_all(cases, lambda case: run_case(case, course, judge))
    metrics = settings.judge_metrics_enabled
    summary: dict[str, Any] = {m: agreement(results, m) for m in metrics}
    if args.repeat > 1:
        summary["flip_rate"] = {m: flip_rate(results, m) for m in metrics}
    summary["model_calls"] = client.total
    return report(results, out=args.out, header=header, summary=summary)


if __name__ == "__main__":
    sys.exit(main())
