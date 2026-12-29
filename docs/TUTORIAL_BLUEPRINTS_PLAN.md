# Tutorial Blueprints — Composable, Verified, Subject-Neutral Tutorials Plan

**Goal.** Refactor `app/tutorials/` onto the exact same **fixed Blueprint architecture** as Question Blueprints (`ADR-086` / `docs/QUESTION_BLUEPRINTS_PLAN.md`), so:
1. **Professors approve generic Tutorial Blueprints** at the course level (just like Question Blueprints), instead of wiring low-level YAML (`renderer`, `tool`, `inputs`, `checks`).
2. **The Course Assistant agent can fulfill almost any tutorial request** — across Computer Science AND non-CS STEM/humanities courses — via **Composable Tier-1 Blueprints** (reusing `app/stimuli/` and deterministic Python execution/steppers) plus a **Tier-2 `interactive_html` sandbox** (Playwright-verified) for bespoke live controls/sliders.
3. **BKT adaptive scaffolding (`worked → faded → cue → none`) becomes faster and genuinely interactive:** generate only **`full`** (`WORKED`) + **`cue`** (`CUE`), and render **`faded`** deterministically in the UI with interactive *"Predict → Reveal"* controls — cutting LLM generation cost by ~40–50% while eliminating passive text fading and awkward "faded charts/diagrams."

**Scope & Compatibility Rule (agreed with owner).**
- **Do not migrate existing courses, recipes, or tutorial blocks.** Existing data does not need to keep working or be backfilled.
- **Creating a new course must work cleanly end-to-end:** course creation (with Tutorial Blueprints picker) → Course Assistant design → approve → pre-generate / live-generate tutorial blocks → preview/approve on Tutorials page → adaptive student session (`worked` / `faded` / `cue` / `none`).
- Database schema changes still use proper **Alembic revisions** (starting from `0040_quiz_question_blueprints.py`, SQLAlchemy constructs only, Postgres-compatible per `CLAUDE.md`).

---

## Architecture Overview (Symmetric with Question Blueprints)

| Layer | Questions (`ADR-086`) | Tutorials (`ADR-087`) |
|---|---|---|
| **Shared Visual Primitives** | `app/stimuli/` (`code`, `diagram`, `chart`, `table`, `svg`) | **Reuses `app/stimuli/`** + KaTeX-enabled `markdown` |
| **Fixed Generic Catalog** | `app/assessment/blueprints.py` | `app/tutorials/blueprints.py` (14 blueprints in 5 groups) |
| **Professor Approval** | `courses.allowed_blueprints` | `courses.allowed_tutorial_blueprints` |
| **Course Design / Agent Layer** | `QuestionStyle` (`blueprint_id` + framing) | `TutorialRecipe` (`blueprint_id` + framing; **no manual `renderer`/`tool`/`inputs`/`checks`**) |
| **Stored Artifact** | `QuestionRow(blueprint_id=...)` | `TutorialBlockRow(blueprint_id=...)` |
| **Verification** | 4-stage deterministic validator | Deterministic payload/stimulus + execution + guidance checks (Playwright only for `interactive_html`) |

### The 14 Generic Tutorial Blueprints (5 Groups)

| Group | Blueprint ID | Presentation (`renderer`) | Mode | Allowed Guidance | Deterministic Guarantees |
|---|---|---|---|---|---|
| **Explanations** | `concept_markdown` | `markdown` | `direct` | `worked`, `faded`, `cue` | Non-empty Markdown (KaTeX math supported); optional `takeaway` faded in UI; `cue` enforces short word/no-list/no-code cap |
| | `worked_steps` | `state_stepper` | `direct` | `worked`, `faded` | 2–8 ordered Markdown/KaTeX steps; `faded` hides final 1–2 steps behind *"Try this step → Reveal"* |
| | `composed_lesson` | `composed` | `direct` | `worked`, `faded` | Ordered list of 1–4 typed sections (`markdown`, `diagram`, `table`, `chart`, `code`, `verified_code`) + optional `takeaway`; every section passes its `app/stimuli/` or execution check |
| **Visual & Data** | `diagram_walkthrough` | `diagram` | `direct` | `worked`, `faded`, `cue` | Shared `DiagramStimulus` (`mermaid_problems` + auto-quoted labels) + walkthrough; `cue` enforces ≤4 nodes |
| | `table_walkthrough` | `table` | `direct` | `worked`, `faded` | Shared `TableStimulus` (`table_problems`: rectangular, non-empty headers) + walkthrough |
| | `chart_walkthrough` | `chartjs` | `direct` | `worked`, `faded`, `cue` | Shared `ChartStimulus` (`chart_problems`, axis titles, scatter `{x, y}`) + walkthrough |
| **Code** | `verified_code_example` | `verified_code` | `verified_run` | `worked`, `faded` | Python runs via shared executor; displayed `stdout` is **real captured output** (never LLM-guessed); `faded` hides `stdout` behind *"Predict the output → Reveal"* |
| | `code_trace_stepper` | `code_stepper` | `python_trace` | `worked`, `faded` | Native React debugger backed by `sys.settrace` (`tools/python_trace.py`); line notes validated against source line count; **no iframe, no Playwright**; `faded` hides final step notes behind Reveal |
| **Programmatic** | `prog_diagram_stepper` | `state_stepper` | `programmatic_steps` | `worked`, `faded` | Sandboxed Python `generate()` emits 2–12 verified Mermaid frames + optional state dict (BFS, Dijkstra, Alpha-Beta, DFAs, biological cycles); every frame passes `mermaid_problems` |
| | `prog_table_stepper` | `state_stepper` | `programmatic_steps` | `worked`, `faded` | Sandboxed Python `generate()` emits 2–12 verified Table frames (DP, sorting, LRU cache, Gaussian elimination, ICE tables, truth tables); every frame passes `table_problems` |
| | `prog_svg_visual` | `svg` | `programmatic` | `worked`, `faded` | Sandboxed Python `generate()` draws matplotlib/vector SVG (stored via `app/stimuli/storage.py`) + walkthrough (free-body diagrams, plots, grids, distributions) |
| | `prog_svg_stepper` | `state_stepper` | `programmatic_steps` | `worked`, `faded` | Sandboxed Python `generate()` emits 2–8 SVG frames (Riemann sums, gradient descent, projectile motion, tax shifts); every SVG validated and stored via `save_svg` |
| **Media & Custom** | `lecture_video_clip` | `video_clip` | `video_clip` | `worked` | Grounded YouTube clip (`end > start`, playable course video chunk); no LLM content hallucination |
| | `interactive_html` | `html` | `direct` | `worked`, `faded` | Sandboxed `<iframe sandbox="allow-scripts">` with network-blocking CSP; Playwright verifies load + zero console/network errors + interactive smoke test |

---

## Core Design Rules (Apply to Every Milestone)

1. **No subject names in blueprints, payloads, or validators.** Courses get subject richness from their material and recipes, never branches in `app/tutorials/blueprints.py`.
2. **Single source of truth for visuals (`app/stimuli/`).** `app/tutorials/` imports `DiagramStimulus`, `ChartStimulus`, `TableStimulus`, `CodeStimulus`, `SvgStimulus`, `mermaid_problems`, `chart_problems`, `table_problems`, `code_problems`, `svg_problems`, and `save_svg` from `app/stimuli/` — never duplicate Mermaid/Chart schemas.
3. **Zero Playwright for 13/14 blueprints.** Only `interactive_html` uses `app/tutorials/html_check.py`. Native React `CodeStepper` and `StateStepper` render structured JSON directly.
4. **Two stored artifacts, three served guidance levels:**
   - Pre-generation & live generation only create **`WORKED`** (`full`) blocks and **`CUE`** blocks (for cue-capable blueprints).
   - `composer.py` serves `WORKED` blocks with `served_guidance = FADED` when BKT mastery is `MEDIUM` (for blueprints allowing `faded`), and the frontend renders interactive *"Predict → Reveal"* controls deterministically.
5. **Strict import layering (`tests/test_boundaries.py`):**
   - `app/adaptive/` never imports `app.generation`, `app.personalization`, or `app.web`.
   - `app/tutorials/blueprints.py` and `payloads.py` stay pure (no DB/web/generation imports; only `app.domain`, `app.stimuli`, `pydantic`, `graders`).
   - Long LLM work goes through a single service entry point per operation (job-queue ready per `CLAUDE.md`).
6. **Paid tests:** Never run `pytest -m integration` without asking the user first.

---

## Frozen Contracts (Written First in `tb1`)

### Tutorial Presentation Enum (`app/domain/enums.py`)

Extend `TutorialRenderer` (keeping existing values intact for DB compatibility):
```python
class TutorialRenderer(StrEnum):
    MARKDOWN = "markdown"
    MERMAID = "mermaid"           # legacy alias; new diagram_walkthrough uses DIAGRAM or MERMAID
    DIAGRAM = "diagram"
    TABLE = "table"
    CHARTJS = "chartjs"
    SVG = "svg"
    VERIFIED_CODE = "verified_code"
    CODE_STEPPER = "code_stepper"
    STATE_STEPPER = "state_stepper"
    COMPOSED = "composed"
    HTML = "html"
    VIDEO_CLIP = "video_clip"
```

### Key Payload Contracts (`app/tutorials/payloads.py`)

```python
class MarkdownPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    markdown: str = Field(min_length=1)
    #: Optional final takeaway / check-yourself answer: shown open in worked,
    #: collapsed behind "Check yourself -> Reveal" in faded.
    takeaway: str = ""
    takeaway_prompt: str = ""  # e.g. "Before revealing, predict the final result:"

class StimulusWalkthroughPayload(BaseModel):
    """Shared by diagram_walkthrough, table_walkthrough, chart_walkthrough, prog_svg_visual."""
    model_config = ConfigDict(extra="forbid")
    title: str = ""
    stimulus: Stimulus          # typed per blueprint (Diagram / Table / Chart / Svg)
    explanation: str = ""       # empty allowed for cue
    takeaway: str = ""
    takeaway_prompt: str = ""

class VerifiedCodePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = ""
    code: str = Field(min_length=1)
    language: str = "python"
    #: Real captured stdout from running `code` on the shared executor (never LLM-written).
    stdout: str = ""
    explanation: str = Field(min_length=1)

class CodeStepperPayload(BaseModel):
    """Native React debugger payload (replaces hardcoded HTML string + Playwright)."""
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    code: str = Field(min_length=1)
    trace: list[TraceStep] = Field(min_length=1)
    notes: list[LineNote] = Field(default_factory=list)

class StepFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    note: str = Field(min_length=1)
    #: Optional Markdown/KaTeX body (used by `worked_steps`).
    markdown: str = ""
    #: Optional validated visual (Mermaid / Table / SVG / Chart / Code).
    stimulus: Stimulus | None = None
    #: Optional key-value state snapshot shown beside the visual (e.g., queue, dist, hits).
    state: dict[str, str] = Field(default_factory=dict)

class StateStepperPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    steps: list[StepFrame] = Field(min_length=2, max_length=12)
    #: How many trailing steps hide their note/conclusion behind "Reveal" in `faded` mode.
    fade_last: int = Field(default=1, ge=1, le=3)

class ComposedSection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["markdown", "stimulus", "verified_code"]
    markdown: str | None = None
    stimulus: Stimulus | None = None
    code: str | None = None
    stdout: str | None = None

class ComposedLessonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = ""
    sections: list[ComposedSection] = Field(min_length=1, max_length=4)
    takeaway: str = ""
    takeaway_prompt: str = ""
```

### Tutorial Blueprint Contract (`app/tutorials/blueprints.py`)

```python
TutorialBlueprintGroup = Literal["explanations", "visual", "code", "programmatic", "media"]
TutorialGenerationMode = Literal[
    "direct", "verified_run", "python_trace", "programmatic", "programmatic_steps", "video_clip"
]

@dataclass(frozen=True)
class TutorialBlueprint:
    id: str
    label: str
    group: TutorialBlueprintGroup
    renderer: TutorialRenderer
    mode: TutorialGenerationMode
    #: Guidance levels this blueprint supports when serving (`faded` is UI-derived from `worked`).
    guidance_levels: tuple[GuidanceLevel, ...]
    #: Stimulus kind carried inside the payload or per step (`none` if text/html/video only).
    stimulus_kind: StimulusKind = "none"
    #: Fixed renderer & authoring rules injected into the block writer prompt.
    rules: str = ""
    #: Plain-English guidance for the Course Designer LLM on when to pick this blueprint.
    when_to_use: str = ""
    #: Plain-English summary of what deterministic verification guarantees.
    verified_by: str = ""
    #: True when the blueprint can only run if Playwright is installed (`interactive_html`).
    requires_browser: bool = False
    #: True when the blueprint requires a playable course video (`lecture_video_clip`).
    requires_video: bool = False
```

---

## Milestones

Execute sequentially (`tb1` → `tb7`), one milestone per Claude session, committing only when asked. Run the listed gates at the end of each milestone.

---

### `tb1` — ADR-087 & Tutorial Blueprint Registry + Payload Validators

**Deliverable.** The 14 generic Tutorial Blueprints, shared `app/stimuli/` payload contracts, and deterministic payload + guidance validators exist and are unit-tested in isolation.

**Files to create / modify:**
- `docs/DECISIONS.md` — Append **ADR-087** documenting Tutorial Blueprints (`Presentation × Mode × Checks`), shared `app/stimuli/`, native React steppers, and `full` + UI-faded + `cue` scaffolding.
- `app/domain/enums.py` — Add new `TutorialRenderer` values (`diagram`, `table`, `svg`, `verified_code`, `code_stepper`, `state_stepper`, `composed`).
- `app/tutorials/payloads.py` — Define all frozen payload models above plus `draft_model_for(blueprint, level)` (e.g., `verified_code_example` draft asks for `{title, code, explanation}` without `stdout`; `code_trace_stepper` asks for `StepperDraft`; `programmatic*` asks for `ProgramDraft`).
- `app/tutorials/blueprints.py` — Define `TutorialBlueprint`, `TUTORIAL_BLUEPRINTS` (all 14), `TUTORIAL_BLUEPRINTS_BY_ID`, `get_tutorial_blueprint()`, `offerable_tutorial_blueprints(has_video=..., has_browser=...)`.
- `app/tutorials/validators.py` — Deterministic validation for every blueprint payload:
  - Stimulus validation delegated directly to `app.stimuli.checks` (`mermaid_problems`, `chart_problems`, `table_problems`, `code_problems`, `svg_problems`).
  - `composed_lesson`: validates every section (`1..4` sections, each non-empty and passing its stimulus/code check).
  - `state_stepper`: validates `2..12` frames, every frame's `stimulus` (when expected by blueprint) matches `blueprint.stimulus_kind` and passes its stimulus check, and consecutive frames are not all identical.
  - `code_stepper`: validates `trace` non-empty and every `LineNote.line <= len(code.splitlines())`.
  - **Deterministic `cue` guidance checks:**
    - `concept_markdown` cue: ≤ 60 words, no fenced code blocks (` ``` `), no Markdown tables (`|---|`), no bulleted lists.
    - `diagram_walkthrough` cue: valid Mermaid with ≤ 5 declared nodes and ≤ 2 sentences of explanation.
    - `chart_walkthrough` cue: valid ChartSpec with ≤ 1 dataset and ≤ 6 labels.

**Acceptance Criteria:**
1. All 14 blueprints are registered with non-empty `label`, `when_to_use`, `verified_by`, and valid `guidance_levels`.
2. Every blueprint's `draft_model_for(bp, WORKED)` and (where supported) `draft_model_for(bp, CUE)` builds a valid Pydantic schema.
3. Deterministic validators catch bad Mermaid, ragged tables, mismatched chart lengths, out-of-range stepper line notes, identical stepper frames, and bloated `cue` payloads (code fences / walls of text).
4. Subject-neutrality scan confirms no subject/preset words appear in `app/tutorials/blueprints.py`, `payloads.py`, or `validators.py`.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_tutorial_blueprints.py tests/test_boundaries.py`
- `.\.venv\Scripts\python.exe -m ruff check app graders tests`

---

### `tb2` — Persistence (`0041`), Thin `TutorialRecipe` & All 5 Generation Modes

**Deliverable.** DB carries `blueprint_id` on `tutorial_blocks` and `allowed_tutorial_blueprints` on `courses`; all 5 tutorial generation modes (`direct`, `verified_run`, `python_trace`, `programmatic`/`programmatic_steps`, `video_clip`) generate and deterministically validate blocks.

**Files to create / modify:**
- `app/persistence/migrations/versions/0041_tutorial_blueprints.py` (down_revision `"0040_quiz_question_blueprints"`):
  - Add nullable `blueprint_id: String(64)` (indexed) to `tutorial_blocks`.
  - Widen `tutorial_blocks.renderer` column to `String(32)` (batch alter for SQLite/Postgres safety).
  - Add nullable `allowed_tutorial_blueprints_json: Text` to `courses`.
  - Clean `upgrade()` and `downgrade()`, SQLAlchemy constructs only.
- `app/persistence/models.py`:
  - Add `blueprint_id: Mapped[str | None]` to `TutorialBlockRow` and `allowed_tutorial_blueprints: Mapped[list[str] | None]` to `CourseRow`.
- `app/tutorials/schema.py` & `app/tutorials/checks.py`:
  - Add `blueprint_id: str | None = None` to `TutorialRecipe`. When `blueprint_id` is set, `renderer` and default `guidance_levels` derive automatically from the blueprint (no manual `tool`/`inputs`/`checks` required!). Validate `guidance_levels` is a non-empty subset of `blueprint.guidance_levels`.
- `app/tutorials/programmatic.py` (new, reusing `app/figures/computed.py` + `app/generation/programmatic.py` allowlist/limits):
  - Single entry point `generate_programmatic_block(blueprint, ...)`: runs sandboxed Python `generate()` once under timeout & output cap.
  - Supports:
    - `prog_svg_visual`: script prints `{"title", "stimulus": {"kind": "svg", "svg": ..., "alt", "caption"}, "explanation", "takeaway", "takeaway_prompt"}` → saves SVG via `save_svg(course_id, svg)` → validates payload.
    - `prog_diagram_stepper` / `prog_table_stepper` / `prog_svg_stepper`: script prints `{"title", "steps": [{"title", "note", "stimulus": ..., "state": {...}}, ...], "fade_last": 1}` → saves any `svg` frames via `save_svg` → validates every frame with `app/tutorials/validators.py`.
- `app/tutorials/generator.py`:
  - Dispatch on `blueprint.mode`:
    - `direct`: one structured LLM call (+ 1 repair retry with deterministic `validators.py` errors); for `composed_lesson`, if any section has `kind="verified_code"`, execute its Python on the shared executor and fill `stdout` (failing & retrying if execution fails!).
    - `verified_run` (`verified_code_example`): LLM writes `{title, code, explanation}`; execute `code` on shared executor; inject real `stdout`; fail & retry on parse/runtime error or timeout.
    - `python_trace` (`code_trace_stepper`): run `python_trace()` on shared executor (supports caller-supplied `code` from a wrong question OR LLM-written snippet); save structured `CodeStepperPayload` JSON directly (**no `stepper_html`, no Playwright!**).
    - `programmatic` / `programmatic_steps`: call `app/tutorials/programmatic.py` (+ 1 repair retry on crash/invalid JSON/stimulus error).
    - `video_clip`: call existing `clips.py`.
    - `interactive_html`: call `html_check.py` (Playwright).
  - Stamp `row.blueprint_id = blueprint.id` on saved `TutorialBlockRow`.
- `app/tutorials/html_check.py`:
  - Keep exclusively for `interactive_html`. Add a lightweight **interaction smoke check** after load: assert non-empty rendered `scrollHeight >= 40`, click up to 3 visible `<button>` elements and dispatch `input`/`change` on up to 2 `<input type="range">` controls, failing if any `pageerror` or `console.error` occurs.

**Acceptance Criteria:**
1. Alembic `upgrade head` and `downgrade -1` pass cleanly.
2. Fake-LLM + real local executor tests pass for all 5 modes:
   - `verified_code_example` injects real `stdout` and retries when code raises an exception.
   - `code_trace_stepper` records real `sys.settrace` steps into `CodeStepperPayload` without Playwright.
   - `prog_diagram_stepper`, `prog_table_stepper`, `prog_svg_visual`, and `prog_svg_stepper` execute real Python scripts, store SVGs in `figure_dir` (keys only in DB), and reject scripts with broken Mermaid / ragged tables / identical frames.
   - `composed_lesson` validates mixed `[markdown, diagram, table, verified_code]` sections.
   - `concept_markdown` (`cue`) rejects a draft containing a code block or >60 words and succeeds on repair retry.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_tutorial_blueprints.py tests/test_tutorial_generation_blueprints.py tests/test_boundaries.py`
- `.\.venv\Scripts\python.exe -m ruff check app graders tests`

---

### `tb3` — Serving (`full` + UI-Faded + `cue`) & Pre-Generation / Live Queue

**Deliverable.** Pre-generation and live generation only write `WORKED` (`full`) and `CUE` blocks; `composer.py` serves `WORKED` blocks as interactive `faded` when BKT mastery is `MEDIUM`, and tightens per-screen block counts.

**Files to create / modify:**
- `app/tutorials/composer.py`:
  - Tighten `BLOCK_COUNT` to `{GuidanceLevel.WORKED: 2, GuidanceLevel.FADED: 2, GuidanceLevel.CUE: 1}`.
  - Update `guidance_for(mastery, last_correct)`:
    - `LOW` mastery → `WORKED` (up to 2 blocks).
    - `MEDIUM` mastery → `FADED` (up to 2 blocks); if `last_correct is False` → `WORKED` (up to 2 blocks).
    - `HIGH` mastery (`< 0.95`): if `last_correct is False` → `WORKED` capped at **1 focused block** (avoid dumping a wall of blocks for a single slip); otherwise `CUE` (1 block).
    - `>= 0.95` and `last_correct is not False` → `None`.
  - Update `compose(...)` to return `list[ServedTutorialBlock]` (pairing `block: TutorialBlockRow` with `served_guidance: GuidanceLevel`):
    - When `level == FADED`, select from `WORKED` (`full`) blocks whose recipe's blueprint allows `GuidanceLevel.FADED`, tagging them with `served_guidance=GuidanceLevel.FADED` (falling back to any `FADED`-stored legacy block if present).
- `app/tutorials/jobs.py` & `app/tutorials/live.py`:
  - `stored_levels_for(recipe)`: only plan `GuidanceLevel.WORKED` (if `WORKED` or `FADED` in `recipe.guidance_levels`) and `GuidanceLevel.CUE` (if `CUE` in `recipe.guidance_levels`) — **never schedule a separate `FADED` LLM call** for blueprint recipes!
  - In `plan_live_block`, map a `FADED` serving request to checking/queueing the recipe's `WORKED` (`full`) block.
- `app/tutorials/serving.py` & `app/web/routes/api/schemas.py`:
  - Update `StudentTutorialBlockOut` and `TutorialBlockOut` to include `blueprint_id: str | None = None`, and publish `served_guidance` as `guidance_level` on `StudentTutorialBlockOut`.

**Acceptance Criteria:**
1. Composer unit tests prove: `LOW → worked` (max 2), `MEDIUM → faded` serving the stored `WORKED` block with `served_guidance="faded"`, `HIGH` correct → `cue` (max 1), `HIGH` wrong → 1 focused `worked` block, `>= 0.95` correct → `[]`.
2. Pre-generation planner for a recipe supporting `[worked, faded, cue]` schedules exactly **2** jobs (`worked` + `cue`), not 3; for `[worked, faded]`, schedules **1** job (`worked`).
3. Live tutorial queue for a `MEDIUM`-mastery student queues a `worked` block when missing and never queues duplicate `faded` jobs.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_composer.py tests/test_live_tutorials.py tests/test_tutorial_blueprints.py`
- `.\.venv\Scripts\python.exe -m ruff check app graders tests`

---

### `tb4` — Capabilities Boundary, Course Designer Agent & Course Catalog API

**Deliverable.** Course creation, `capabilities_text()`, and the Course Assistant design/approval flow operate symmetrically over `allowed_tutorial_blueprints` and `TUTORIAL_BLUEPRINTS`.

**Files to create / modify:**
- `app/curriculum/capabilities.py`:
  - Update `capabilities_text()` to list Tutorial Blueprints dynamically from `offerable_tutorial_blueprints()` grouped cleanly (Explanations, Visual & data, Code, Programmatic, Media & custom), mirroring `blueprint_lines()` for Question Blueprints.
- `app/course_design/design.py` & `app/course_design/approve.py`:
  - Replace `DesignRecipe.form` / `_PlanRecipe.form` with `blueprint_id: str`.
  - `_valid_recipes()` enforces `item.blueprint_id in allowed_tutorial_blueprints` (hard boundary, ADR-077) and drops `lecture_video_clip` when `!has_video`.
  - Update `RECIPE_SYSTEM` to explain when to pick `composed_lesson`, `worked_steps`, `prog_diagram_stepper`, `prog_table_stepper`, `prog_svg_visual` / `prog_svg_stepper`, `code_trace_stepper`, `verified_code_example`, `lecture_video_clip`, and `interactive_html`.
  - Simplify `approve_design` + `app/tutorials/experimental.py` (`draft_recipe`): the drafter writes only `{slug, name, summary, prompt, guidance_levels}` for the fixed `blueprint_id` (no `renderer`/`tool`/`inputs`/`checks` errors possible!).
- `app/agent/tools.py` & `app/agent/agent.py`:
  - Ensure when a professor chats with the agent asking for a specific tutorial (e.g., *"add a Dijkstra step-through"* or *"make a learning-rate slider"*), the agent picks the best matching approved `blueprint_id` from the course's catalog and drafts/saves the recipe cleanly.
- `app/web/routes/api/courses.py`, `app/web/routes/api/schemas.py`, `app/web/routes/api/tutorials.py`:
  - Add `tutorial_blueprint_groups` to `GET /api/catalog`.
  - Accept `allowed_tutorial_blueprints: list[str] | None` on `POST /api/courses` and `PATCH /api/courses/{id}` (new courses default to all offerable tutorial blueprints).
- Regenerate frontend API types: `cd frontend; pnpm run api:types`.

**Acceptance Criteria:**
1. `capabilities_text()` lists every offerable tutorial blueprint with zero hardcoded subject names.
2. `_valid_recipes()` rejects any unknown or course-disallowed `blueprint_id` with a clear drop note.
3. Fake-LLM course design + approval tests pass for 3 dissimilar courses (e.g., *Data Structures & Algorithms*, *Physics*, *Biology*), drafting valid blueprint recipes with zero manual `renderer`/`tool`/`checks` fields.
4. `frontend/src/lib/api/schema.d.ts` is regenerated cleanly.

**Gates:**
- `.\.venv\Scripts\python.exe -m pytest tests/test_capabilities.py tests/test_course_design.py tests/test_tutorial_blueprints.py tests/test_recipes.py`
- `.\.venv\Scripts\python.exe -m ruff check app graders tests`

---

### `tb5` — Frontend Native Tutorial Renderers, KaTeX & Interactive UI Fading

**Deliverable.** All 14 Tutorial Blueprints render natively in React with KaTeX math, shared `<StimulusRenderer>`, and interactive *"Predict → Reveal"* fading when `guidance === "faded"`.

**Files to create / modify:**
- `frontend/src/components/tutorial/markdown-block.tsx`:
  - Enable `remarkMath` and `rehypeKatex` (already installed in `frontend/package.json`!) and import KaTeX CSS where appropriate (`globals.css` if not already loaded).
  - Add optional `takeaway` / `takeawayPrompt` + `guidance` prop: shown open when `guidance !== "faded"`, collapsed behind a **"Check yourself → Reveal"** button when `guidance === "faded"`.
- `frontend/src/components/tutorial/code-stepper-block.tsx` (new):
  - Native React Back / Next stepper for `code_stepper` (`CodeStepperPayload`): highlights active line, renders Variables table + Output panel + line note.
  - When `guidance === "faded"`: shows notes for the first half of steps and hides notes (and final output preview) on the trailing steps behind a **"Predict what happens next → Reveal"** button.
- `frontend/src/components/tutorial/state-stepper-block.tsx` (new):
  - Native React Back / Next stepper for `state_stepper` (`StateStepperPayload`): step counter, title, `<MarkdownBlock>` (when `markdown` present), `<StimulusRenderer>` (when `stimulus` present: Mermaid / Table / SVG / Chart / Code), optional key-value `state` table, and step `note`.
  - When `guidance === "faded"`: hides the last `fade_last` step(s)' `note` (and `markdown`/`state` conclusion) behind a **"Try this step → Reveal"** button.
- `frontend/src/components/tutorial/verified-code-block.tsx` (new):
  - Renders `<CodeStimulus>` + real captured `stdout` panel + `<MarkdownBlock>` explanation.
  - When `guidance === "faded"`: hides `stdout` + explanation behind **"Predict the output → Reveal"**.
- `frontend/src/components/tutorial/composed-block.tsx` (new):
  - Renders `sections[]` in order (`<MarkdownBlock>`, `<StimulusRenderer>`, `<VerifiedCodeBlock>`) plus optional collapsible `takeaway` in `faded` mode.
- `frontend/src/components/tutorial/stimulus-walkthrough-block.tsx` (new):
  - Shared renderer for `diagram`, `table`, `chartjs` (upgraded with `x_title`/`y_title`/scatter), and `svg` tutorial blocks via `<StimulusRenderer>` + explanation + optional faded `takeaway`.
- `frontend/src/components/tutorial/renderer-registry.tsx` & `student-tutorial-blocks.tsx`:
  - Pass `guidance?: "worked" | "faded" | "cue"` into `TutorialBlockView` and every renderer.
  - Register all new renderer keys (`diagram`, `table`, `svg`, `verified_code`, `code_stepper`, `state_stepper`, `composed`) alongside `markdown`, `mermaid`, `chartjs`, `html`, `video_clip`.

**Acceptance Criteria:**
1. KaTeX inline (`$E = mc^2$`) and display (`$$...$$`) math render in `MarkdownBlock` without raw HTML injection (`skipHtml` preserved).
2. `CodeStepperBlock` steps Back/Next through a real Python trace and hides trailing notes behind Reveal in `faded` mode.
3. `StateStepperBlock` steps through `worked_steps` (Markdown), `prog_diagram_stepper` (Mermaid), `prog_table_stepper` (Table), and `prog_svg_stepper` (SVG via `<img>`, never inline), hiding trailing steps behind Reveal in `faded` mode.
4. `VerifiedCodeBlock` hides `stdout` until Reveal in `faded` mode.
5. `ComposedBlock` renders mixed `[markdown, diagram, table, verified_code]` cleanly.

**Gates:**
- `cd frontend; pnpm tsc --noEmit`
- `cd frontend; pnpm biome lint src`
- `cd frontend; pnpm vitest run src/components/tutorial`

---

### `tb6` — New-Course Picker, Course Assistant Design Card & Tutorials Management UI

**Deliverable.** Professors pick/approve generic Tutorial Blueprints when creating a new course (matching Question Blueprints), see `blueprint_id` badges on Course Assistant design cards, and preview blocks in `worked` / `faded` / `cue` on the Tutorials page.

**Files to create / modify:**
- `frontend/src/app/courses/question-type-picker.tsx` (or sibling `tutorial-blueprint-picker.tsx`) & `frontend/src/app/courses/new-course-dialog.tsx`:
  - Add a collapsible **Tutorial blueprints** section right under **Question blueprints** in `NewCourseDialog` (same grouped checkbox UI, all offerable blueprints enabled by default, sent only if modified).
  - Also expose in course edit/settings dialog so professors can toggle blueprints (e.g., turn `interactive_html` on/off) anytime.
- `frontend/src/components/agent/design-card.tsx`:
  - Display `blueprint_id` badge on each planned tutorial recipe (mirroring Question styles).
- `frontend/src/app/courses/[courseId]/tutorials/` & `frontend/src/app/experimental_tutorial/`:
  - Show `blueprint_id` badge on each recipe card.
  - Add a **`Worked` / `Faded` preview toggle** on full tutorial blocks so professors can immediately inspect both the worked and interactive-faded student experience.
  - Simplify the recipe builder UI so selecting a `blueprint_id` handles renderer/checks automatically (no manual `tool`/`inputs`/`checks` YAML boilerplate).

**Acceptance Criteria:**
1. Creating a new course lets the professor expand, toggle, and save `allowed_tutorial_blueprints` cleanly (and defaults to all offerable blueprints when untouched).
2. Course Assistant design card renders planned tutorial recipes with their `blueprint_id` labels.
3. Tutorials page previews any `full` block in both `worked` and `faded` modes.

**Gates:**
- `cd frontend; pnpm tsc --noEmit`
- `cd frontend; pnpm biome lint src`
- `cd frontend; pnpm vitest run src/app/courses src/components/agent src/app/experimental_tutorial`

---

### `tb7` — End-to-End Verification Across CS & Non-CS New Courses

**Deliverable.** Automated end-to-end proof that a brand-new course works cleanly across both Question Blueprints and Tutorial Blueprints, plus full repo gates.

**Automated Verification (no paid LLM calls):**
1. Write `tests/test_new_course_tutorial_blueprints_e2e.py`:
   - Create a brand-new course via API with selected `allowed_tutorial_blueprints`.
   - Run Course Design (`design_curriculum` → `suggest_recipes` → `approve_design`) with a fake LLM selecting diverse Tutorial Blueprints (`concept_markdown`, `worked_steps`, `composed_lesson`, `verified_code_example`, `code_trace_stepper`, `prog_diagram_stepper`, `prog_table_stepper`, `prog_svg_visual`).
   - Run tutorial pre-generation job:
     - Assert **zero** separate `FADED` LLM calls were scheduled.
     - Assert every generated block passes deterministic `validators.py` checks (with real Python execution for `verified_code_example`, `code_trace_stepper`, and all `prog_*` blueprints).
   - Freeze a question set and run a student adaptive session across mastery bands:
     - `LOW` mastery → receives `worked` blocks (≤ 2).
     - `MEDIUM` mastery → receives `full` blocks tagged `guidance_level="faded"`.
     - `HIGH` mastery → receives `cue` block (1 short block).
     - `>= 0.95` mastery → receives `[]`.
2. Run full gates:
   - `.\.venv\Scripts\python.exe -m pytest`
   - `.\.venv\Scripts\python.exe -m ruff check app graders tests`
   - `cd frontend; pnpm tsc --noEmit; pnpm biome lint src; pnpm vitest run src`
3. Manual browser smoke test via `scripts/dev.ps1 restart`: create a new course, check Question + Tutorial blueprint pickers, preview `CodeStepper`, `StateStepper`, `ComposedBlock`, and interactive `faded` Reveal controls.

**Optional Paid Verification (ASK USER BEFORE RUNNING):**
- On a scratch DB copy outside the repo, create 3 brand-new courses (*Data Structures & Algorithms*, *Physics*, *Biology or Economics*), run Course Assistant design + tutorial pre-generation, and report:
  - Tutorial Blueprints selected per course
  - Deterministic first-pass & post-retry pass rate per blueprint
  - Programmatic stepper (`prog_diagram_stepper`, `prog_table_stepper`, `prog_svg_*`) execution success rate
  - Reduction in total LLM calls vs. legacy 3-level (`worked` + `faded` + `cue`) generation

---

## Explicitly Out of Scope for v1 (Parked for v2)

1. **Backfilling or maintaining legacy pre-blueprint tutorial recipes or blocks.**
2. **Non-Python line-by-line runtime debuggers** (C/Java/JS steppers via Piston — `prog_table_stepper` and `prog_diagram_stepper` already simulate algorithms/state in Python for non-Python courses).
3. **Python-backed data injection inside `interactive_html`** (embedding precomputed JSON tables into custom HTML widgets — clean future upgrade to `interactive_html`).
4. **Student-editable interactive code playgrounds inside tutorials** (writing/submitting code remains owned by Question Blueprints' `code_editor`).
