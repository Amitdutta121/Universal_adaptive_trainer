---
id: TASK-148
title: 'Fix 2 stale backend tests: config provider rejection and preview_styles limit'
status: To Do
assignee: []
created_date: '2026-12-01 07:22'
labels: []
dependencies: []
ordinal: 99000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found while gating ADR-101 (2026-11-30). tests/test_config.py::test_anthropic_and_openai_providers_are_rejected expects ValidationError but ADR-068 made anthropic/openai valid providers. tests/test_agent_tools.py::test_preview_styles_refuses_more_than_three_as_a_retry_to_the_model gets no RetryPromptPart: app/agent/tools.py preview_styles no longer refuses 4 styles (uncommitted branch change). Decide whether the tests or the code are right.
<!-- SECTION:DESCRIPTION:END -->
