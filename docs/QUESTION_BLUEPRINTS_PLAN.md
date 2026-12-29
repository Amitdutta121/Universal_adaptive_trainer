# Question Blueprints — Compositional Stimulus × Response × Verification Plan

**Goal.** Replace the current split between `QuestionType`, `StyleFigure`, and optional `answer_check` with a single, clean, deterministic **3-axis Blueprint architecture** designed to support **any Computer Science subject** (Intro Programming, Data Structures & Algorithms, Discrete Math & Theory, Architecture & OS, Databases, Networks, AI/ML, Software Engineering) with zero subject-specific branching.

**Scope & Compatibility Rule (agreed with owner).**
- **Do not migrate existing courses, questions, or styles.** Existing data does not need to keep working or be backfilled.
- **Creating a new course must work cleanly end-to-end:** course creation → course assistant design → approve → generate rounds → deterministic validation & review → adaptive student session & static quiz.
- Database schema changes still use proper **Alembic revisions** (starting from `0038_quiz_question_types.py`, SQLAlchemy constructs only, Postgres-compatible per `CLAUDE.md`) so upgrading an existing DB file never crashes.

---

## Architecture Overview

Every assessment item is defined by three orthogonal, code-owned axes composed into a **fixed catalog of Blueprints**:

1. **Stimulus (`app/stimuli/`) — What the student reads alongside `prompt`:**
   - `none` — prompt text only (light Markdown)
   - `code` — `{language, source}` (syntax-highlighted; `language` defaults to `"python"`, also supports `"pseudocode"`, and leaves room for `"c"`, `"cpp"`, `"java"`, `"javascript"`, `"sql"`)
   - `diagram` — `{source, alt, caption}` (Mermaid flowchart/sequence/class/ER/mindmap/timeline)
   - `chart` — `{chart: ChartSpec, alt, caption}` (Chart.js bar/line/pie/doughnut/scatter)
   - `table` — `{columns, rows, alt, caption}` (structured rectangular data table: truth tables, DP tables, cache traces, routing/page tables, DB relations)
   - `svg` — `{file, alt, caption}` (content-addressed SVG file in `FIGURE_DIR`, rendered via `<img>` never inline)

2. **Response (`app/responses/` + `graders/`) — How the student answers and is graded:**
   - `multiple_choice` → radio/buttons → `structured.choice` (single index)
   - `multiple_select` → checkboxes → `structured.choice` (comma-separated indices `"0,2"`, already supported in `graders/structured.py`)
   - `true_false` → two buttons → `structured.choice` (`answer_by="text"`)
   - `short_text` → text input → `text.normalized_match` (with deterministic normalizer mode: `exact | whitespace_folded | case_insensitive | token_sequence | binary_hex`)
   - `numeric` → number + optional unit → `quantity.units`
   - `equation` → math input → `symbolic.expression_equivalence`
   - `ordering` → drag-to-order (`allow_indent: bool`) → `structured.ordering` (indent-0 for BFS/protocol/algorithm step ordering; indented for Parsons code ordering — already supported in `graders/structured.py`)
   - `code_editor` → code editor (optional `starter_code`, `language`) → `code.python.tests`

3. **Generation / Verification Mode:**
   - `direct` — LLM outputs `{topic_id, subtopic_ids, prompt, <stimulus>, <response>, explanation}` in one structured call; verified deterministically by Stimulus + Response + Blueprint Cross-Checks.
   - `programmatic` — LLM outputs a sandboxed Python `generate(seed)` program that computes K copies of `{prompt, <stimulus>, <response>, explanation}` from the same data/algorithm. **Decoupled from SVG:** a programmatic blueprint can emit `none`, `table`, `diagram`, `chart`, `svg`, or `code`!

4. **Blueprint (`app/assessment/blueprints.py`) — Fixed, curated `(Stimulus, Response, Mode, Cross-Checks)`:**
   - Only registered Blueprints are legal. The LLM never invents arbitrary combinations.
   - **Course Style (`app/styles/`)** stays as a thin pedagogical layer on top of one `blueprint_id`: course-specific `name`, `summary`, `difficulty_range`, subtopic mapping, and 2 worked examples validated by that Blueprint's deterministic checks.

---

## Core Design Rules (Apply to Every Milestone)

1. **No subject names in stimuli, responses, or blueprints.** Everything is subject-neutral; CS courses get their richness from their material and the fixed CS-capable catalog.
2. **All structural and verification checks are deterministic (ADR-004).** Every Blueprint declares exact deterministic checks across 4 stages:
   - Stage 1: Grounding (`check_shared`)
   - Stage 2: Stimulus checks (`stimulus.validate`)
   - Stage 3: Response checks + Grader spec check (`response.validate` + `check_gradable`)
   - Stage 4: Blueprint cross-checks (`blueprint.cross_checks`)
   No soft-passing `answer_check` escape hatch: if a Blueprint promises execution verification, a crash or mismatch is a hard deterministic failure that triggers retry or drop.
3. **Honest verification labels.** `code_trace_mcq` proves the answer by executing `code` and checking `stdout` equals the correct option and collides with no distractor. `code_analysis_mcq` checks only that `code` parses/executes cleanly and leaves conceptual verification to the blind solver/judges.
4. **Strict import layering (`tests/test_boundaries.py`):**
   - `graders/` imports only stdlib, `pydantic`, `pint`, `sympy` (never `app`).
   - `app/stimuli/` and `app/responses/` import only `app.domain`, `app.assessment.specs`, `app.validation.report` / `runner`, `pydantic`, `graders` — never `app.generation`, `app.adaptive`, `app.persistence`, or `app.web`.
   - `app/adaptive/` never imports `app.generation`, `app.personalization`, or `app.web`.
   - `app/coverage/` never imports `app.generation`; `app/generation/` never imports `app.retrieval`.
5. **Strict student whitelist (`StudentView` / `ServedQuestionOut`).** Answer keys (`correct_option_index`, `correct_indices`, `correct_answer`, `expected`, `value`, `calculation`, `correct_order`, `reference_solution`, `tests`, `program`) can never leak into student payloads.
6. **Paid tests:** Never run `pytest -m integration` without explicit user confirmation.

---

## Frozen Contracts (Written First in `bp1`)

### Stimulus Contract (`app/stimuli/schema.py`)

```python
class CodeStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["code"] = "code"
    language: str = "python"  # "python", "pseudocode", later "c", "java", "sql", ...
    source: str = Field(min_length=1)

class DiagramStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["diagram"] = "diagram"
    source: str = Field(min_length=1)
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""

class ChartStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["chart"] = "chart"
    chart: ChartSpec
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""

class TableStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["table"] = "table"
    columns: list[str] = Field(min_length=1)
    rows: list[list[str]] = Field(min_length=1)
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""

class SvgStimulus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["svg"] = "svg"
    file: str = Field(min_length=1)  # "<course_id>/<sha256>.svg"
    alt: str = Field(min_length=1, pattern=r"\S")
    caption: str = ""

Stimulus = Annotated[
    CodeStimulus | DiagramStimulus | ChartStimulus | TableStimulus | SvgStimulus,
    Field(discriminator="kind"),
]
```

### Blueprint Contract (`app/assessment/blueprints.py`)

```python
StimulusKind = Literal["none", "code", "diagram", "chart", "table", "svg"]
ResponseKind = Literal[
    "multiple_choice",
    "multiple_select",
    "true_false",
    "short_text",
    "numeric",
    "equation",
    "ordering",
    "code_editor",
]
GenerationMode = Literal["direct", "programmatic"]

CrossCheck = Callable[[dict[str, Any], Executor], list[QuestionCheck]]

@dataclass(frozen=True)
class QuestionBlueprint:
    id: str
    label: str
    group: Literal["quick", "code", "maths", "visual", "programmatic"]
    stimulus: StimulusKind
    response: ResponseKind
    mode: GenerationMode
    cross_checks: tuple[CrossCheck, ...] = ()
    #: Fixed renderer & authoring rules injected into the generator prompt.
    rules: str = ""
    #: Plain-English guidance for the Course Designer LLM on when to pick this blueprint.
    when_to_use: str = ""
    #: Plain-English summary of what deterministic verification guarantees.
    verified_by: str = ""
    #: Optional response config overrides (e.g., {"allow_indent": False} for general ordering,
    #: {"code_language": "python"} for code blueprints, {"normalizer": "exact"} for short_text).
    options: Mapping[str, Any] = field(default_factory=dict)
```

### Starter v1 Blueprint Catalog (22 Fixed Blueprints)

| Blueprint ID | Stimulus | Response | Mode | Deterministic Cross-Checks / Guarantees |
|---|---|---|---|---|
| `text_mcq` | `none` | `multiple_choice` | `direct` | Unique options, valid index, explanation |
| `text_multi_select` | `none` | `multiple_select` | `direct` | Unique options, ≥1 valid correct index, explanation |
| `text_tf` | `none` | `true_false` | `direct` | Boolean key, explanation |
| `text_short` | `none` | `short_text` | `direct` | Non-empty expected text + normalizer spec |
| `text_numeric` | `none` | `numeric` | `direct` | `eval(calculation) ≈ value`; answer not in prompt |
| `text_equation` | `none` | `equation` | `direct` | SymPy valid, variables match, answer not in prompt |
| `text_ordering` | `none` | `ordering` (`allow_indent=False`) | `direct` | Every block used once (BFS/DFS/protocol/algorithm steps) |
| `code_parsons` | `none` | `ordering` (`allow_indent=True`) | `direct` | Every block used once + reconstructed Python compiles |
| `code_writing` | `none` | `code_editor` | `direct` | Reference parses and passes 100% of hidden tests | (removed, ADR-087)
| `code_trace_text` | `code` | `short_text` | `direct` | `run(code).stdout == expected_output` |
| `code_trace_mcq` | `code` | `multiple_choice` | `direct` | `run(code).stdout == correct_option` AND `!= any distractor` |
| `code_trace_tf` | `code` | `true_false` | `direct` | `run(code)` prints `True`/`False` matching `correct_answer` |
| `code_analysis_mcq` | `code` | `multiple_choice` | `direct` | `code` parses & runs cleanly (conceptual answer judged) |
| `code_completion` | `code` | `code_editor` | `direct` | Starter has blank marker & differs from reference; ref passes tests |
| `code_debugging` | `code` | `code_editor` | `direct` | Buggy starter parses & **fails ≥1 test**; ref passes all tests |
| `diagram_mcq` | `diagram` | `multiple_choice` | `direct` | Valid Mermaid + choice checks |
| `diagram_tf` | `diagram` | `true_false` | `direct` | Valid Mermaid |
| `diagram_numeric` | `diagram` | `numeric` | `direct` | Valid Mermaid + `eval(calculation) ≈ value` |
| `chart_mcq` | `chart` | `multiple_choice` | `direct` | Valid Chart.js spec |
| `chart_numeric` | `chart` | `numeric` | `direct` | Valid Chart.js spec + `eval(calculation) ≈ value` |
| `table_mcq` | `table` | `multiple_choice` | `direct` | Valid rectangular table |
| `table_numeric` | `table` | `numeric` | `direct` | Valid rectangular table + `eval(calculation) ≈ value` |
| `prog_text_numeric` | `none` | `numeric` | `programmatic` | `generate(seed)` emits K distinct valid copies (e.g. CIDR/binary/combinatorics) |
| `prog_text_short` | `none` | `short_text` | `programmatic` | `generate(seed)` emits K distinct valid copies (e.g. hex/binary/trace) |
| `prog_table_numeric` | `table` | `numeric` | `programmatic` | `generate(seed)` emits K tables + verified numeric keys (DP/cache/prob) |
| `prog_table_mcq` | `table` | `multiple_choice` | `programmatic` | `generate(seed)` emits K tables + verified MCQ keys (truth tables/schedules) |
| `prog_diagram_mcq` | `diagram` | `multiple_choice` | `programmatic` | `generate(seed)` emits K Mermaid graphs/trees + verified MCQ keys (Dijkstra/BFS/Alpha-Beta) |
| `prog_diagram_numeric` | `diagram` | `numeric` | `programmatic` | `generate(seed)` emits K Mermaid graphs/trees + verified numeric keys |
| `prog_svg_mcq` | `svg` | `multiple_choice` | `programmatic` | `generate(seed)` emits K SVGs + verified MCQ keys |
| `prog_svg_numeric` | `svg` | `numeric` | `programmatic` | `generate(seed)` emits K SVGs + verified numeric keys |

*(Note: 30 entries in one declarative Python tuple — zero duplicated code because they reuse just 6 Stimuli + 8 Responses + ~6 small cross-check functions.)*

---

## Milestones

Execute sequentially (`bp1` → `bp7`), one milestone per Claude session, committing cleanly between milestones only when asked. Run the listed gates at the end of every milestone.

---

### `bp1` — ADR-086 & Core Registries (`app/stimuli/`, `app/responses/`, `app/assessment/blueprints.py`)

**Deliverable.** The 3-axis contracts, validators, schema composer, and fixed Blueprint registry exist and are thoroughly unit-tested in isolation.

**Files to create / modify:**
- `docs/DECISIONS.md` — Append **ADR-086** documenting the 3-axis Blueprint architecture (`Stimulus × Response × Generation Mode → Blueprint → Style`), superseding `QuestionType × StyleFigure` + optional `answer_check`.
- `app/stimuli/__init__.py`, `schema.py`, `checks.py`, `text.py`, `storage.py`:
  - Move/reuse Mermaid (`mermaid_problems`, `quote_mermaid_labels`), Chart.js (`_chart_problems`), and SVG storage (`save_svg`, `read_svg`, `FIGURE_KEY`) from `app/figures/`. Keep thin re-exports in `app/figures/` until `bp2`/`bp4` finishes cleanup if needed.
  - Add `CodeStimulus` (`language`, `source`, Python AST parse check when `language == "python"`).
  - Add `TableStimulus` (`columns`, `rows`, `alt`, `caption`; check non-empty headers, every row length == `len(columns)`, at least 1 row).
  - Implement `stimulus_as_text(stimulus)` for all 5 non-none stimuli (used by dedup, blind solver, judges).
  - Implement `stimulus_student_view(stimulus)` returning only safe display fields.
- `app/responses/__init__.py`, `base.py`, `multiple_choice.py`, `multiple_select.py`, `true_false.py`, `short_text.py`, `numeric.py`, `equation.py`, `ordering.py`, `code_editor.py`:
  - Port response-only logic from `app/question_types/` (draft models, `columns_from_draft`, `grading_plan`, response-only `authoring_checks`, `student_view`).
  - `multiple_select.py`: `options: list[str]`, `correct_option_indices: list[int]` (min 1, unique, in-range), deterministic shuffle preserving index mapping, graded via `structured.choice` (`"correct": indices`).
  - `short_text.py`: `expected: str`, optional `normalizer: Literal["exact", "whitespace_folded", "case_insensitive", "token_sequence", "binary_hex"] = "exact"`. Add matching rewrite/normalization in `grading_plan` (keeping `graders/text.py` untouched or adding clean opt-in flag if needed).
  - `ordering.py`: support `allow_indent: bool` (from blueprint `options`); run Python `compile()` check **only** when `allow_indent=True` and code-mode is set.
  - `code_editor.py`: `reference_solution`, `tests`, optional `starter_code` (populated from `stimulus.source` when paired with `code` stimulus).
- `app/assessment/blueprints.py`:
  - Define `QuestionBlueprint`, `BLUEPRINTS`, `BLUEPRINTS_BY_ID`, `offerable_blueprints()`.
  - Implement `compose_draft_model(blueprint)` using `pydantic.create_model` (cached): merges `TaxonomyClaim` + `prompt` + optional `stimulus` (typed to that blueprint's exact Stimulus model; omitted for `none` and `svg` in `direct` mode) + response fields + `explanation`.
  - Implement deterministic cross-checks:
    - `check_code_trace_text`: execute `stimulus.source`, assert exit 0 + `normalize_output(stdout) == normalize_output(expected)`.
    - `check_code_trace_mcq`: execute `stimulus.source`, assert exit 0, `stdout` matches `options[correct_option_index]` (normalized), and `stdout` matches **no** distractor option.
    - `check_code_trace_tf`: execute `stimulus.source`, assert exit 0, `stdout.strip().lower()` is `"true"` or `"false"` and matches `correct_answer`.
    - `check_code_runs`: execute `stimulus.source`, assert parses & exits 0 within timeout (for `code_analysis_mcq`).
    - `check_code_completion`: assert `stimulus.source` has blank marker (`_BLANK_MARKER`) and differs from `reference_solution`.
    - `check_code_debugging`: assert `stimulus.source` parses and **fails at least one test** in `tests` (while `check_gradable` proves `reference_solution` passes all tests).
- `app/assessment/specs.py`:
  - Add `plan_for_blueprint(blueprint_id: str, content: dict, tests: object = None) -> GradingPlan` dispatching through `app/responses/`.

**Acceptance Criteria:**
1. Every blueprint in `BLUEPRINTS` composes a valid Pydantic draft model via `compose_draft_model`.
2. Every stimulus check rejects malformed inputs (bad Mermaid, ragged table rows, unparseable Python, invalid SVG key, mismatched chart lengths).
3. Every cross-check catches seeded defects (`code_trace_mcq` catches wrong key AND distractor collision; `code_debugging` catches starter code that passes tests; `code_completion` catches stub equal to reference).
4. `multiple_select` and indent-0 `ordering` grade accurately through `graders/structured.py`.
5. Subject-neutrality test confirms no subject/preset names appear in `app/stimuli/`, `app/responses/`, or `app/assessment/blueprints.py`.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_blueprints*.py tests/test_stimuli*.py tests/test_responses*.py tests/test_boundaries.py`
- `.\.venv\Scripts\python.exe -m ruff check .`

---

### `bp2` — Persistence, Domain & Uniform 4-Stage Deterministic Validator

**Deliverable.** `QuestionRow` and `Question` carry `blueprint_id`; `DeterministicQuestionValidator` runs the 4-stage Blueprint pipeline; dedup, blind solver, and judges read `stimulus_as_text`.

**Files to create / modify:**
- `app/persistence/migrations/versions/0039_question_blueprints.py`:
  - Add nullable `blueprint_id: String(64)` column (indexed) to `questions`.
  - Add nullable `allowed_blueprints_json: JsonObject/JSON` column to `courses` (list of enabled blueprint IDs for new courses).
  - Clean `upgrade()` and `downgrade()`, SQLAlchemy constructs only.
- `app/persistence/models.py` & `app/domain/questions.py`:
  - Add `blueprint_id: str | None = None` to `QuestionRow` and `Question`.
  - Add `allowed_blueprints: list[str] | None = None` to `CourseRow`.
- `app/validation/service.py`:
  - Route validation through the 4-stage Blueprint pipeline when `question.blueprint_id` is set:
    1. `check_shared(question, session)`
    2. `check_stimulus(blueprint, content)`
    3. `check_response(blueprint, content)` + `check_gradable(question, content)`
    4. `check_cross(blueprint, content, executor)`
  - Remove soft-pass `app/validation/answer_computed.py` and its call site (hard deterministic checks replace it).
- `app/validation/gradable.py`:
  - Use `plan_for_blueprint` when `question.blueprint_id` is set.
- `app/retrieval/duplicates.py`:
  - Update `embed_text` to include `stimulus_as_text(content.get("stimulus"))` so two questions with identical wording and different tables/diagrams/code are not flagged as duplicates.
- `app/generation/solve.py`:
  - Update `student_view` to read `stimulus_as_text(content.get("stimulus"))`, make `SOLVE_SYSTEM` subject-neutral (currently says `"intro Python quiz"` on line 38!), and support `multiple_select` as well as `multiple_choice` and `true_false`.
- `app/evaluation/prompts.py`:
  - Include `stimulus_as_text(content.get("stimulus"))` in judge payloads (replacing figure-only text helper).

**Acceptance Criteria:**
1. Alembic `upgrade head` and `downgrade -1` succeed cleanly on SQLite.
2. `DeterministicQuestionValidator.validate()` returns failing checks with actionable retry evidence for stimulus errors, response errors, grader spec errors, and cross-check errors.
3. Dedup produces distinct embeddings for same-prompt questions with different tables/diagrams/code.
4. Blind solver formats stimulus text cleanly and audits `multiple_choice`, `multiple_select`, and `true_false`.
5. `tests/test_boundaries.py` passes (all import layering rules intact).

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_validation*.py tests/test_boundaries.py tests/test_solve*.py tests/test_duplicates*.py`
- `.\.venv\Scripts\python.exe -m ruff check .`

---

### `bp3` — Generation Pipeline (`direct` + Stimulus-Agnostic `programmatic`)

**Deliverable.** Generation runs entirely from `blueprint_id`. Both `direct` and `programmatic` (`generate(seed)`) work for any Blueprint, including programmatic generation of `none`, `table`, `diagram`, `chart`, and `svg` stimuli.

**Files to create / modify:**
- `app/generation/spec.py`:
  - Add `blueprint_id: str` to `QuestionSpec` (primary selector; derive `question_type` / `kind` from `blueprint.response` for compatibility with coverage/adaptive rows).
- `app/generation/prompts.py`:
  - Build generation prompt from:
    - Blueprint `rules` (fixed renderer contract for the stimulus + response instructions)
    - Style pedagogical summary & examples
    - Grounding chunks & taxonomy
  - Remove `ANSWER_CHECK_DESCRIPTION` / optional `answer_check` prompt plumbing.
- `app/generation/programmatic.py` (generalizing `app/generation/computed.py`):
  - Single service entry point `generate_programmatic_question(...)` (job-queue ready per `CLAUDE.md`).
  - `program_instructions(blueprint, settings)` dynamically renders the exact JSON schema that `generate(seed)` must print:
    - `prompt`, `explanation`, response fields from `blueprint.response`
    - When `blueprint.stimulus == "svg"`: `"stimulus": {"kind": "svg", "svg": <svg text>, "alt": ..., "caption": ...}` → saved via `save_svg(course_id, svg)` to `{"kind": "svg", "file": key, "alt": ..., "caption": ...}`.
    - When `blueprint.stimulus in ("table", "diagram", "chart", "code")`: `"stimulus"` matches that Stimulus's Pydantic schema directly (no file storage needed!).
    - When `blueprint.stimulus == "none"`: no `"stimulus"` field required.
  - Validate **all K copies** against `compose_draft_model(blueprint)` + full 4-stage `DeterministicQuestionValidator` + check that copies actually vary across seeds (reject identical copies).
  - Support `regenerate_copy(session, question_id, ordinal)` for any programmatic blueprint (not just SVG).
- `app/generation/base.py`, `app/generation/service.py`, `app/generation/rounds.py`:
  - Dispatch on `blueprint.mode`: `"direct"` → `generate_with_retries(..., response_model=compose_draft_model(blueprint))`; `"programmatic"` → `generate_programmatic_question(...)`.
  - Apply deterministic option shuffling for `multiple_choice` AND `multiple_select` drafts.
  - Stamp `row.blueprint_id = blueprint.id` on saved `QuestionRow`.

**Acceptance Criteria:**
1. Fake-LLM test for `direct` generation of `code_trace_mcq`: attempt 1 returns wrong option → deterministic cross-check fails with exact stdout evidence → attempt 2 fixes option → passes and stores `blueprint_id="code_trace_mcq"`.
2. Fake-LLM test for `direct` generation of `table_numeric`: validates table + `calculation == value` and stores cleanly.
3. Fake-LLM + real local executor tests for `programmatic` generation across **3 distinct stimuli**:
   - `prog_diagram_mcq` (Python generates a weighted graph in Mermaid + runs shortest path + emits MCQ)
   - `prog_table_numeric` (Python generates a cache/DP/probability table + computes exact numeric value)
   - `prog_svg_numeric` (Python generates matplotlib SVG + computes value; SVG saved to `figure_dir`, `QuestionVariantRow` stores only key)
   - `prog_text_numeric` (Python generates randomized CIDR/combinatorics problem with no stimulus)
4. A `generate(seed)` script that produces identical outputs across all seeds is rejected.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_generation*.py tests/test_programmatic*.py tests/test_rounds*.py`
- `.\.venv\Scripts\python.exe -m ruff check .`

---

### `bp4` — Styles, Capability Boundary & Course Designer Agent

**Deliverable.** Creating a new course and designing it in the Course Assistant selects from the fixed Blueprint catalog, drafts valid course styles with deterministic example validation, and launches generation rounds cleanly.

**Files to create / modify:**
- `app/styles/schema.py`:
  - Update `QuestionStyle`: replace `question_type` + `figure` with `blueprint_id: str` (keep computed property `response_type` if helpful).
  - Unify `ExampleQuestion`: `prompt: str`, `stimulus: Stimulus | None = None`, `answer_fields: dict[str, Any]` (or clean uniform fields validated directly through `compose_draft_model(blueprint)`), `explanation: str`, `grounding: str = ""`.
- `app/styles/checks.py`:
  - Delete `HAND_MAPPED_TYPES` special-casing! Validate every `ExampleQuestion` by turning it into `content` via `compose_draft_model(blueprint)` and running the **exact same 4-stage deterministic validator** (for `programmatic` blueprints, validate the example's static preview copy without requiring a `generate(seed)` script on the card).
- `app/styles/drafting.py`:
  - Give the style drafter the exact `blueprint_id`, its `rules`, and the JSON schema of `compose_draft_model(blueprint)` so drafted examples match the contract on the first try.
- `app/curriculum/capabilities.py`:
  - Update `capabilities_text()` to enumerate the fixed Blueprints from `offerable_blueprints()`, grouped cleanly (Quick checks, Code & execution, Visual & data, Programmatic/parameterized), stating exact capabilities and boundaries (e.g., Python execution today; non-Python languages are pseudocode/conceptual until Piston runtimes are enabled).
- `app/course_design/design.py` & `app/course_design/approve.py`:
  - `_PlanStyle` and `DesignStyle` take `blueprint_id: str` instead of `question_type` + `figure`.
  - `_valid_styles` checks `item.blueprint_id in allowed_blueprints` (code-enforced hard boundary, ADR-077).
  - `STYLE_SYSTEM` guides the Course Designer on when to pick `programmatic` vs `direct`, `table` vs `diagram` vs `chart` vs `svg`, `code_trace_*` vs `code_analysis_mcq`, `multiple_select`, and `text_ordering`.
  - `approve_design` drafts styles for each new `blueprint_id`, saves them, saves the setup, and starts Round 1 when material is ready.
- `app/assessment/catalog.py`:
  - Expose blueprint catalog metadata for course creation (`GET /api/catalog` or course create payload). When creating a **new course**, default `allowed_blueprints` to all offerable blueprints (professor can toggle groups/blueprints if desired).

**Acceptance Criteria:**
1. `capabilities_text()` lists only offerable blueprints from `app/assessment/blueprints.py` with zero hardcoded subject names.
2. `_valid_styles()` drops any unknown or disallowed `blueprint_id` with an explicit note.
3. Fake-LLM tests for `suggest_styles` + `approve_design` on 3 distinct CS course briefs (e.g., *Data Structures & Algorithms*, *Computer Networks*, *Intro Python*) produce valid styles whose examples pass deterministic 4-stage validation.
4. `app/styles/checks.py` rejects a drafted `code_trace_mcq` style whose example's code prints a different value than its marked option.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_course_design*.py tests/test_styles*.py tests/test_capabilities*.py`
- `.\.venv\Scripts\python.exe -m ruff check .`

---

### `bp5` — API Contracts, Strict Student Whitelist & Adaptive/Quiz Scoring

**Deliverable.** All backend API endpoints expose the unified `blueprint_id`, `stimulus`, and `response` view; adaptive sessions and static quizzes serve and grade every v1 Blueprint with zero answer leakage.

**Files to create / modify:**
- `app/web/routes/api/schemas.py`:
  - Define `StimulusOut` (discriminated union matching `CodeStimulus | DiagramStimulus | ChartStimulus | TableStimulus | SvgStimulus` — read-only, no `program` or keys).
  - Update `ServedQuestionOut` and quiz serving schema:
    - `blueprint_id: str | None`
    - `response_type: ResponseKind`
    - `prompt: str`
    - `stimulus: StimulusOut | None = None`
    - Response widget fields: `options: list[str] | None`, `multi_select: bool = False`, `blocks: list[ParsonsBlockOut] | None`, `allow_indent: bool = True`, `starter_code: str | None`, `code_language: str | None`, `answer_hint: str | None`, `takes_unit: bool | None`.
  - Update `QuestionDetailOut`, `StyleOut`, `DesignStyleOut`, `CatalogOut`, and `CourseCreateIn` to expose `blueprint_id` and blueprint metadata (grouped catalog).
- `app/adaptive/scoring.py` & `app/adaptive/service.py`:
  - Grade using `plan_for_blueprint(question.blueprint_id, variant_or_question_content, tests)` so `multiple_select`, `ordering` (with and without indent), `short_text` normalizers, and all programmatic variants score accurately.
  - Ensure `attempt.id`-seeded variant selection works for **every** programmatic blueprint (`question_variants` already stores full `content` JSON per copy!).
- `app/web/routes/api/courses.py`, `questions.py`, `setup.py`, `quizzes.py`, `figures.py`:
  - Wire `allowed_blueprints` on new course creation and blueprint filters on question browser / quiz builder.
- Regenerate frontend OpenAPI types: `cd frontend; pnpm run api:types`.

**Acceptance Criteria:**
1. **Whitelist leakage test:** For every single Blueprint in `BLUEPRINTS`, serialize `ServedQuestionOut` and assert none of `correct_option_index`, `correct_option_indices`, `correct_answer`, `expected`, `expected_output`, `value`, `calculation`, `correct_order`, `reference_solution`, `tests`, `program`, or `explanation` appear anywhere in the JSON.
2. End-to-end API tests (create course → approve design → serve question → submit right & wrong answers) pass for all 8 response types (`multiple_choice`, `multiple_select`, `true_false`, `short_text`, `numeric`, `equation`, `ordering`, `code_editor`) and for a programmatic `table` and `diagram` variant.
3. `frontend/src/lib/api/schema.d.ts` is regenerated and matches the backend schema cleanly.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_api*.py tests/test_adaptive*.py tests/test_quizzes*.py`
- `.\.venv\Scripts\python.exe -m ruff check .`

---

### `bp6` — Frontend Stimulus Renderers, Response Widgets & New-Course UI

**Deliverable.** The Next.js UI renders all 5 non-none Stimuli and all 8 Response widgets cleanly across student sessions, static quizzes, instructor review queue, style cards, and course creation/design.

**Files to create / modify:**
- `frontend/src/components/stimulus/`:
  - `table-stimulus.tsx` — clean accessible HTML `<table>` with `caption`, header styling, horizontal scroll for wide CS tables (truth tables, DP tables, routing/cache tables).
  - `code-stimulus.tsx` — wraps `QuestionCode` with language label (`Python`, `Pseudocode`, etc.).
  - `stimulus-renderer.tsx` — single dispatcher over `stimulus.kind`: `code`, `diagram` (Mermaid strict), `chart` (Chart.js), `table`, `svg` (`<img src="/api/figures/...">`).
- `frontend/src/components/question-body.tsx`:
  - Render `<PromptText>` + `<StimulusRenderer stimulus={stimulus} />` (replaces separate `figure` + `code` props everywhere).
- `frontend/src/lib/question-types/` (keyed by `response_type`):
  - Add `multiple-select.tsx` (checkbox group submitting comma-separated indices `"0,2"`, plus `ReviewContent` highlighting all correct options vs selected).
  - Add `short-text.tsx` (generalized from `output-prediction.tsx`).
  - Update `parsons.tsx` → `ordering.tsx`: respect `allow_indent` (hide left/right indent controls and indent styling when `allow_indent === false` for BFS/step-ordering questions!).
  - Update `code-editor.tsx` (unifying `coding`, `code-completion`, `debugging`): pre-populate editor with `starter_code` when present (for completion/debugging), show `code_language` badge.
- Instructor & Course UI:
  - `frontend/src/app/courses/new-course-dialog.tsx` & `question-type-picker.tsx` — let new courses pick from the grouped Blueprint catalog (defaulting to CS-ready blueprints).
  - `frontend/src/components/question-setup/example-question.tsx` — render unified `stimulus` + `answer_fields` cleanly.
  - `frontend/src/app/courses/[courseId]/review/` — show `blueprint_id` badge, `<QuestionBody>` (with `<StimulusRenderer>`), all K copies for any `programmatic` blueprint (not just SVGs!), and deterministic verification badges.
  - `frontend/src/app/courses/[courseId]/assistant/` — display `blueprint_id` clearly on proposed Course Design style cards.

**Acceptance Criteria:**
1. Every stimulus kind (`code`, `diagram`, `chart`, `table`, `svg`) renders cleanly in student session, past-attempt review, instructor review queue, and style preview cards.
2. All 8 response widgets (`multiple_choice`, `multiple_select`, `true_false`, `short_text`, `numeric`, `equation`, `ordering` [indent on & off], `code_editor` [empty & pre-filled]) submit valid answers and render review feedback.
3. Programmatic copy viewer renders K copies side-by-side for `table`, `diagram`, `svg`, and `none` programmatic questions.

**Gates:**
- `cd frontend; pnpm tsc --noEmit`
- `cd frontend; pnpm biome lint src`
- `cd frontend; pnpm vitest run src`

---

### `bp7` — End-to-End Verification on New CS Courses

**Deliverable.** Proof that creating a brand-new CS course works end-to-end across multiple CS domains.

**Automated Verification (no paid LLM calls):**
1. Write `tests/test_new_course_blueprints_e2e.py`:
   - Create a brand-new course via API.
   - Run Course Design (`design_curriculum` → `suggest_styles` → `approve_design`) with a fake LLM selecting diverse Blueprints (`code_trace_mcq`, `code_debugging`, `table_numeric`, `diagram_mcq`, `text_multi_select`, `text_ordering`, `prog_diagram_mcq`, `prog_table_numeric`).
   - Run Round 1 generation → assert all generated questions pass 4-stage deterministic validation and store `blueprint_id` (plus K `question_variants` for programmatic ones).
   - Approve questions in Review Queue → launch a student adaptive session AND a static quiz → answer questions across all response types → verify exact scores, variant-specific grading, and BKT mastery updates.
2. Run full backend & frontend gates:
   - `.\.venv\Scripts\python.exe -m pytest`
   - `.\.venv\Scripts\python.exe -m ruff check .`
   - `cd frontend; pnpm tsc --noEmit; pnpm biome lint src; pnpm vitest run src`
3. Manual browser smoke test via `scripts/dev.ps1 restart`: create a new course in the UI, inspect design/review/student screens.

**Optional Paid Verification (ASK USER BEFORE RUNNING):**
- On a scratch DB copy outside the repo, create 3 brand-new CS courses (e.g., *Data Structures & Algorithms*, *Computer Networks*, *Intro Python*) with real course materials, run design + Round 1, and report:
  - Blueprints selected by the Course Designer
  - Deterministic first-pass & post-retry pass rate per Blueprint
  - Programmatic `generate(seed)` success rate across `table`, `diagram`, `svg`, `none`
  - Blind-solver agreement rate

---

## Explicitly Out of Scope for v1 (Parked for v2)

Do **not** implement these during `bp1`–`bp7`; the 3-axis architecture already leaves clean slots for them when needed:
1. **Backfilling or maintaining legacy pre-blueprint courses/questions/styles.**
2. **SQL execution grader** (in-memory SQLite grader for DBMS courses — plugs into `code_editor` with `language="sql"` + `table` stimulus).
3. **Multi-language Piston runtimes** (`c`, `cpp`, `java`, `javascript` — plugs into `code` stimulus + `code_editor` response via `graders/executors/piston.py`).
4. **`fill_table` / `multi_blank` response widget** (filling multiple cells of a truth/DP/cache table with partial credit — plugs into `app/responses/`).
5. **Standalone KaTeX `math` stimulus** (light Markdown in `PromptText` can carry inline/display math first; promote to a validated `MathStimulus` only if needed).
6. **Vision-model judge** for rendered SVGs/diagrams.
