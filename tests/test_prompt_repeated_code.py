"""A prompt never repeats the code its question type shows under it (any type with ``code``)."""

from __future__ import annotations

from app.generation.schemas import (
    CodeCompletionDraft,
    DebuggingDraft,
    OutputPredictionDraft,
    drop_repeated_code,
    prompt_fields_from_draft,
)

CODE = "a = -1.9\nb = int(a)\nprint(b)"
TAXONOMY = {"topic_id": 1, "subtopic_ids": [1]}


def test_drops_a_block_that_repeats_the_code() -> None:
    prompt = f"What does this print?\n\n```python\n{CODE}\n```\n"
    assert drop_repeated_code(prompt, CODE) == "What does this print?"


def test_ignores_trailing_spaces_and_blank_lines() -> None:
    prompt = f"Before\n```\n\n{CODE.replace(chr(10), '  ' + chr(10))}\n\n```\nAfter"
    assert drop_repeated_code(prompt, CODE) == "Before\n\nAfter"


FUNC = "def f(x):\n    if x:\n        return 1  # bug\n    return 0"


def test_matches_flattened_indentation_and_an_added_heading_comment() -> None:
    # Both shapes came from real generated debugging questions.
    flattened = "def f(x):\nif x:\nreturn 1  # bug\nreturn 0"
    assert drop_repeated_code(f"Fix it:\n```python\n {flattened}\n```\nWhy?", FUNC) == (
        "Fix it:\n\nWhy?"
    )
    commented = f"# Buggy function\n\n{FUNC}"
    assert drop_repeated_code(f"Fix it:\n```python\n{commented}\n```", FUNC) == "Fix it:"


def test_keeps_a_block_whose_code_differs_by_more_than_layout() -> None:
    fixed = FUNC.replace("return 1", "return 2")
    prompt = f"Compare:\n```python\n{fixed}\n```"
    assert drop_repeated_code(prompt, FUNC) == prompt


def test_keeps_blocks_with_other_code_and_prompts_without_code() -> None:
    prompt = "Compare with:\n```python\nprint(1)\n```"
    assert drop_repeated_code(prompt, CODE) == prompt
    assert drop_repeated_code(prompt, None) == prompt
    assert drop_repeated_code("No code here.", CODE) == "No code here."


def test_never_leaves_an_empty_prompt() -> None:
    prompt = f"```python\n{CODE}\n```"
    assert drop_repeated_code(prompt, CODE) == prompt


def test_every_type_with_code_is_stored_without_the_repeat() -> None:
    prompt = f"Look at the code.\n\n```python\n{CODE}\n```"
    tests = [{"stdout": "-1\n"}]
    drafts = [
        OutputPredictionDraft(
            prompt=prompt, code=CODE, expected_output="-1", explanation="x", **TAXONOMY
        ),
        CodeCompletionDraft(
            prompt=prompt,
            code=CODE,
            reference_solution=CODE,
            tests=tests,
            explanation="x",
            **TAXONOMY,
        ),
        DebuggingDraft(
            prompt=prompt,
            code=CODE,
            reference_solution=CODE,
            tests=tests,
            explanation="x",
            **TAXONOMY,
        ),
    ]
    for draft in drafts:
        assert prompt_fields_from_draft(draft)[0] == "Look at the code."
