"""Question generation eval: from one known section, does the pipeline make a usable question
that is filed under the subtopic the section teaches?

**Spends API: the ``generation`` role's model for each attempt (up to the retry limit) and the
``judges`` role's model for each enabled judge on each stored question; about $0.01-0.05 per
case, so the whole set is well under a dollar.** Nothing touches ``data/adaptive_trainer.db``.

    python -m scripts.eval_question_generation
    python -m scripts.eval_question_generation --case loops_mc_easy --repeat 3

Cases live in ``tests/fixtures/question_generation_cases.yaml``: one course (material and an
approved taxonomy) and, per case, the section to write from, the question type, the difficulty
and the gold topic and subtopic. It runs the production path,
:meth:`GenerationService.generate_for_chunks` (generate -> deterministic checks with retries ->
judges), and checks the stored question with :func:`check`. The gold subtopic is the
independent signal: the judges only see what the generator claimed.
"""

from __future__ import annotations

import argparse
import statistics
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

CASES = FIXTURES / "question_generation_cases.yaml"


def check(outcome: dict[str, Any], case: dict[str, Any], course: Course) -> list[str]:
    """Why one generated question fails its case; empty when it passes.

    ``outcome`` keys: ``stored``, ``validation_passed``, ``attempts``, ``topic_id``,
    ``subtopic_ids``, ``gate`` (the judges' suggestion or ``None``), ``failed_checks``.
    Case keys: ``topic`` and ``subtopic`` (gold names), ``max_attempts`` (default 3),
    ``gate_not`` (gates the judges must not give, default ``[reject]``).
    """
    if not outcome["stored"]:
        return ["no question was stored"]
    problems = []
    if not outcome["validation_passed"]:
        problems.append(f"deterministic checks failed: {', '.join(outcome['failed_checks'])}")
    most = case.get("max_attempts", 3)
    if outcome["attempts"] > most:
        problems.append(f"{outcome['attempts']} attempts (max {most})")
    if outcome["topic_id"] != course.topics[case["topic"]]:
        problems.append(f"filed under topic {outcome['topic_id']}, gold is {case['topic']!r}")
    if course.subtopics[case["subtopic"]] not in outcome["subtopic_ids"]:
        problems.append(f"subtopics {outcome['subtopic_ids']} miss gold {case['subtopic']!r}")
    if outcome["gate"] in case.get("gate_not", ["reject"]):
        problems.append(f"judges said {outcome['gate']}")
    return problems


def outcome_of(row: Any) -> dict[str, Any]:
    """The facts :func:`check` reads, from a stored question row (or ``None``)."""
    from app.domain.questions import Question

    if row is None:
        return {"stored": False}
    question = Question.model_validate(row)
    report_ = question.validation_report
    evaluation = question.pedagogical_eval or {}
    attempts = question.generation_attempts
    return {
        "stored": True,
        "validation_passed": bool(report_ and report_.passed),
        "failed_checks": [c.name for c in (report_.checks if report_ else []) if not c.passed],
        "attempts": len(attempts),
        "first_attempt_usable": bool(attempts) and attempts[0].usable,
        "topic_id": question.topic_id,
        "subtopic_ids": list(question.subtopic_ids),
        "gate": evaluation.get("gate"),
        "metrics": {m["metric"]: m.get("passed") for m in evaluation.get("metrics", [])},
        "prompt": question.prompt,
    }


def run_case(
    case: dict[str, Any], course: Course, gen: CountingClient, judges: CountingClient
) -> dict[str, Any]:
    from app.domain.enums import Difficulty, QuestionType
    from app.evaluation.service import PedagogicalJudge
    from app.generation.service import GenerationService
    from app.persistence.database import get_session_factory

    before = gen.total + judges.total
    with get_session_factory()() as session:
        service = GenerationService(session, client=gen)
        # Production builds the service without a client, so the judges run on the ``judges``
        # role's model; passing ``gen`` would have them run on the generator's instead.
        service._judge = PedagogicalJudge(session, client=judges)
        rows = service.generate_for_chunks(
            curriculum_version_id=course.version_id,
            question_type=QuestionType(case["question_type"]),
            difficulty=Difficulty(case["difficulty"]),
            source_chunk_ids=[course.chunks[case["section"]]],
        )
        outcome = outcome_of(rows[0] if rows else None)
    return {
        "problems": check(outcome, case, course),
        "model_calls": gen.total + judges.total - before,
        "gold_subtopic_hit": outcome["stored"]
        and course.subtopics[case["subtopic"]] in outcome["subtopic_ids"],
        **outcome,
    }


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    """The pipeline's rates over every run: what RQ2 reports for question generation."""
    stored = [r for r in results if r.get("stored")]
    n = len(results) or 1
    gates: dict[str, int] = {}
    for r in stored:
        gates[str(r["gate"])] = gates.get(str(r["gate"]), 0) + 1

    def rate(key: str) -> float:
        return round(sum(bool(r.get(key)) for r in results) / n, 3)

    return {
        "yield": f"{len(stored)}/{len(results)}",
        "validation_pass_rate": rate("validation_passed"),
        "first_attempt_usable_rate": rate("first_attempt_usable"),
        "mean_attempts": round(statistics.mean(r["attempts"] for r in stored), 2)
        if stored
        else None,
        "gold_subtopic_accuracy": rate("gold_subtopic_hit"),
        "judge_gates": gates,
        "mean_model_calls": round(sum(r.get("model_calls", 0) for r in results) / n, 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", action="append", help="run only these case ids")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--repeat", type=int, default=1, help="runs per case (variance)")
    parser.add_argument("--out", type=Path, default=Path("data/eval_question_generation.json"))
    args = parser.parse_args()

    data = load_cases(args.cases, args.case)
    cases = [
        {**case, "id": case["id"] if args.repeat == 1 else f"{case['id']}#{n}"}
        for case in data["cases"]
        for n in range(1, args.repeat + 1)
    ]
    with fresh_database():
        from app.config import get_settings
        from app.llm import get_structured_client
        from app.persistence.database import get_session_factory
        from app.settings_store import ModelRole, settings_for

        with get_session_factory()() as session:
            course = seed_course(session, data["course"]["material"], data["course"]["taxonomy"])
        gen = CountingClient(get_structured_client())
        judges = CountingClient(
            get_structured_client(
                role=ModelRole.JUDGES, temperature=get_settings().judge_temperature
            )
        )
        header = {
            "generation_model": settings_for(ModelRole.GENERATION).llm_model,
            "judges_model": settings_for(ModelRole.JUDGES).llm_model,
            "judge_metrics": get_settings().judge_metrics_enabled,
        }
        print(f"{header}  ({len(cases)} runs)", flush=True)
        results = run_all(cases, lambda case: run_case(case, course, gen, judges))
    return report(results, out=args.out, header=header, summary=summarize(results))


if __name__ == "__main__":
    sys.exit(main())
