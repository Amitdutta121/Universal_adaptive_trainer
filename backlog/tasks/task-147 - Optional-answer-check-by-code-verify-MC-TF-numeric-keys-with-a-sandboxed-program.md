---
id: TASK-147
title: >-
  Optional answer check by code: verify MC/TF/numeric keys with a sandboxed
  program
status: Done
assignee: []
created_date: '2026-11-17 10:33'
updated_date: '2026-11-17 10:56'
labels:
  - backend
milestone: m-7
dependencies: []
ordinal: 98000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evidence: app/figures/computed.py (program_problems, allowlist), graders/python.py (run_python), app/validation/service.py:35 (where checks run), app/validation/gradable.py (outage handling), app/generation/attempts.py (repair loop), app/generation/solve.py (solve_flag hold pattern), app/question_types/{multiple_choice,true_false,numeric_response}.py.

Plan: the generator may add an optional answer_check (a short Python program, stdlib + EXECUTOR_PACKAGES, that prints only the answer) in the same LLM call, only when the key follows from a calculation or code. A new deterministic check answer_computed runs it once in the executor and compares stdout with the stored key (MC: option index/letter/text; TF: bool; numeric: within the stored tolerance). Outcomes: verified (badge), mismatch, or not checked. No program, or a program that crashes/times out/prints junk = not checked, never a failure. Executor outage = skipped, like gradable.

Decision (confirmed): on a mismatch, send it to the repair loop with both values; if the last attempt still mismatches, the question is dropped (never stored).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 No answer_check: question validates exactly as today; check shown as not checked, never failed
- [x] #2 Program crash, timeout, bad output or forbidden import: not checked, never failed; executor outage: skipped
- [x] #3 Matching program: check passes and the review card shows a verified-by-code badge
- [x] #4 Mismatch: repair prompt names computed vs stored answer; a mismatch after all attempts drops the question
- [x] #5 MC, TF and numeric_response supported; fake-LLM tests for each outcome; golden prompts change only by the optional field
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Optional answer_check field on MC/TF/numeric drafts plus a prompt block; new deterministic answer_computed check (app/validation/answer_computed.py) runs it once in the shared executor and compares with the key (verified / mismatch / not checked; outage raises like gradable). A mismatch is repaired with both values and dropped after the last attempt (chunk/batch/regenerate paths: new; round path: already dropped). Review JudgeRail shows a 'verified by code' chip. Verified: tests/test_answer_computed.py (58), vitest review dir, full pytest = only the 7 known failures, golden diff = only the added block.
<!-- SECTION:FINAL_SUMMARY:END -->
