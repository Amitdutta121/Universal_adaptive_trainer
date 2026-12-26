# Architectural decision log

Stable, append-only record of decisions that shape this codebase. Each entry states the decision,
why it was taken, and what it implies for future work. **Do not delete entries.** When a decision
is replaced, add a new entry and mark the old one superseded, naming the entry that replaces it.

Status values: `accepted` · `superseded by ADR-nnn`

---

## ADR-001 — Two separate adaptation loops

**Status:** accepted

Student adaptation and professor content optimization are separate loops that share only the
question bank.

- The **student loop** reacts to student scores: BKT topic mastery and subtopic weakness decide
  what to ask next.
- The **professor loop** reacts to professor reviews: approve / reject / edit history decides what
  kind of questions to generate.

**Why:** the loops optimize different objectives on different timescales. Mixing them would let
student performance silently redefine what the professor is deemed to prefer, which is both wrong
and untraceable. Keeping them apart also means either can be changed without regression risk to
the other.

**Implications:** `app/adaptive/` must not import `app/personalization/`, and vice versa; a test
in `tests/test_boundaries.py` enforces this. Student scores must never be an input to preference
learning, and preference data must never influence student selection beyond the questions it
produced.

---

## ADR-002 — Question generation is grounded in approved curriculum IDs

**Status:** accepted

Every generation request names a **curriculum version id** and a **subtopic id** from that
version, and the version must be approved. Generation without an approved curriculum is an error,
not a fallback to some default.

**Why:** questions must be traceable to the structure the professor signed off on. Free-form
generation against a topic *name* would drift from the approved curriculum and make later
curriculum edits impossible to reason about.

**Implications:** `GenerationRequest` (in `app/generation/`) requires both ids — they are not
optional fields. The curriculum is **versioned**, and editing an approved curriculum creates a new
version rather than mutating the approved one, so questions keep pointing at what they were
actually written against. `QuestionRow` stores `curriculum_version_id` and `subtopic_id`.

---

## ADR-003 — Generated originals are retained after professor edits

**Status:** accepted

When a professor edits a generated question, the generated text is preserved alongside the edit.
The `original_prompt`, `original_reference_solution` and `original_tests` fields are written once,
at generation time, and are never overwritten.

**Why:** the difference between *what was generated* and *what was accepted* is the highest-value
training signal available for improving the generator. Overwriting the original destroys it
permanently and irrecoverably.

**Implications:** `Question` seeds the `original_*` fields on construction, and
`apply_professor_edit()` is the only sanctioned edit path. Professor reviews are **append-only**
for the same reason: a later review is a new row, never an update. Tests in `tests/test_domain.py`
pin this behaviour.

---

## ADR-004 — Deterministic correctness checks take precedence over LLM judgment

**Status:** accepted

A question is valid only if every **deterministic** check passes. LLM judgment is advisory: it may
add non-deterministic checks and flag concerns, but it can neither rescue a question that failed a
deterministic check nor validate one that had no deterministic checks at all.

**Why:** deterministic checks (does the code parse, does the reference solution pass its own
tests, does it terminate) are reproducible and cheap to trust. LLM judgment is neither, and it
fails in correlated ways with the generator that produced the question — the same model that
wrote a subtly wrong question will happily approve it.

**Implications:** `QuestionValidationReport.passed` considers only checks marked
`deterministic=True`, and an empty report does **not** pass. Deterministic execution checks run via
a local isolated subprocess runner (ADR-023); validation stores a report and never returns a
vacuously empty passing report.

---

## ADR-005 — Base and personalized generators stay distinguishable and versioned

**Status:** accepted

Every generator carries a `GeneratorDescriptor` of `kind` (base | personalized), `name` and
`version`, and that identity is stamped onto every question it produces and copied onto every
review of that question.

**Why:** personalization is only worth having if its effect can be measured. That requires
attributing each question — and each professor verdict — to the exact generator that produced it.
A silent in-place swap from base to personalized would make any later quality comparison
impossible.

**Implications:** `QuestionRow` stores `generator_kind`, `generator_name`, `generator_version`.
`ProfessorReviewRow` copies the generator name and version at review time, so the signal survives
later changes to the question row. Personalized generators are versioned alongside the procedure
that built their preference profile.

---

## ADR-006 — Professor feedback is the authority for professor preference

**Status:** accepted

A professor's preferences are derived from their explicit approve / reject / edit decisions and
comments, and from nothing else.

**Why:** preference is a statement about pedagogical intent, and only the professor can make it.
Inferring it from proxies — student pass rates, engagement, question popularity — would answer a
different question and would quietly overrule the person responsible for the course.

**Implications:** `app/personalization/` reads professor feedback only. Comments are stored
verbatim rather than reduced to tags at write time, because the useful structure is not yet known.
`ProfessorPreferenceProfile.review_count` exposes how much signal a profile rests on, so a profile
built from two reviews is not mistaken for a confident one.

---

## ADR-007 — Server-rendered FastAPI + Jinja2, no frontend framework

**Status:** accepted

The professor UI is server-rendered Jinja2 with a single hand-written CSS file. No SPA framework,
no bundler, no npm dependency.

**Why:** the repository was empty at the start of this work, so there was no existing stack to
preserve, and the professor workflow is forms, tables and review screens — it does not need
client-side state management. Avoiding a JS toolchain keeps the number of ways to run and break
the project to one.

**Implications:** interactive review screens must be built with forms and full-page requests, or
with small amounts of inline JavaScript. If a genuinely interactive surface (e.g. an in-browser
code editor) later justifies a frontend framework, that needs a new ADR — not an ad-hoc
introduction.

---

## ADR-008 — SQLite via SQLAlchemy, schema created with `create_all`, no migration tool yet

**Status:** accepted

Persistence is SQLite through the SQLAlchemy 2.0 ORM. Tables are created with
`Base.metadata.create_all()` on startup. Only the tables the professor pipeline needs now exist:
`books`, `curriculum_versions`, `topics`, `subtopics`, `questions`, `professor_reviews`.

**Why:** SQLite needs no server and suits a single-professor workload. Adding Alembic now would
mean maintaining migrations for a schema that is still being discovered; `create_all` is honest
about that stage. Designing the remaining tables up front would mean guessing at shapes the
features have not yet constrained.

**Implications:** deliberately absent for now — extracted book structure, generator artefacts, and
all student progress tables (BKT state, subtopic weakness, attempt history). Because there are no
migrations, changing an existing column currently means recreating the local database. **A
migration tool must be introduced before the first deployment that holds data worth keeping.**

---

## ADR-009 — Deferred features fail loudly

**Status:** accepted

Each not-yet-implemented subsystem ships a `Null*` implementation behind its `Protocol` that
raises `FeatureNotAvailableError`. Placeholder pages show real (empty) database state and state
plainly what is not implemented.

**Why:** a stub that returns an empty list or a vacuously passing report is indistinguishable from
a working feature with no data. That ambiguity causes exactly the sort of false "it works" claim
this project forbids.

**Implications:** the boundary exists and is typed, so the real implementation is a drop-in
replacement, but nothing can accidentally depend on placeholder output. `tests/test_boundaries.py`
asserts each placeholder raises.

---

## ADR-010 — Configuration only through `app/config.py`

**Status:** accepted

All configuration is read from environment variables (optionally via `.env`) into a typed
`Settings` object. No other module reads `os.environ`. Credentials are `SecretStr`, and the app
must start and serve the whole UI with no LLM credentials configured.

**Why:** one place to look, one place to validate, one place to keep secrets out of logs. Being
runnable without credentials means the UI can be developed and reviewed without a paid API key,
and it makes "LLM not configured" a displayed state rather than a crash.

**Implications:** `Settings.llm_configured` gates LLM-backed features; `require_llm()` raises a
`ConfigurationError` with actionable text when they are called unconfigured. `describe_llm()` is
the only sanctioned way to show LLM status and never reveals the key. `.env` is git-ignored;
`.env.example` documents every variable.

---

## ADR-011 — The instructional section is the unit of the source model

**Status:** superseded by ADR-015 — the "section is the unit" rule carries forward unchanged;
the heuristic extraction described below was removed.

Book extraction preserves **semantic textbook sections**. It never splits text on a token,
character or page budget. One section row is one instructional unit, however long that is.

Structural signals are used in a fixed order of trustworthiness, and each unit records which one
produced it (`StructureSource`) and how much that is worth trusting (`StructureConfidence`):

1. the PDF outline / bookmarks — the publisher's own table of contents (HIGH);
2. Markdown ATX headings (HIGH);
3. a numbered heading corroborated by larger type (MEDIUM);
4. a numbered heading with no typographic corroboration (LOW);
5. the page, preserved as-is, when no heading could be found (LOW).

**Why:** a question grounded in "characters 4000-6000 of chapter 3" cannot be cited, reviewed or
trusted, and an arbitrary boundary routinely cuts an explanation in half. The section is the unit
the textbook's author chose as self-contained, which is exactly what a question needs to be
grounded in and what a professor needs to review.

**Implications:** downstream consumers may chunk a long section internally to fit a model context
window, but that chunking is theirs and is never persisted here. `book_sections.text` always holds
the whole section. Extraction is implemented with `pypdf` — pure Python, no native binaries — for
page text, the outline, and the per-fragment font sizes that typography detection needs. Optical
character recognition is out of scope: a scan with no text layer is rejected outright rather than
stored as a book with empty sections.

---

## ADR-012 — Uncertain structure is marked, never smoothed over

**Status:** accepted — the rule stands. Since ADR-015 the uncertainty is *declared by the book
document* rather than measured by this application, and `FAILED` is gone because an invalid
document is now rejected before any row exists.

Extraction never fabricates a heading. When no heading is found, the unit's `title` is `NULL`, its
confidence is LOW, and the UI labels it by *location* ("Untitled section (Pages 12-13)") rather
than by an invented name. Heading detection is deliberately biased towards missing a heading
rather than inventing one: a candidate is rejected unless its title starts like a title, and
table-of-contents leader lines are excluded.

A book whose extraction lost or could not determine something is `PARTIAL`, never `EXTRACTED`. A
book that yielded no text at all is `FAILED` with the reason attached — not an empty success.

Warnings carry a severity. Only `DEFECT` warnings make a book `PARTIAL`; `INFO` warnings state a
fact without implying a fault (for example, "this PDF has no table of contents", or "this format
carries no page numbers").

**Why:** a fabricated section heading corrupts every citation made against it, and unlike missing
structure it cannot be detected later. Distinguishing severity matters for the same reason a
warning light that is always on is useless: if a perfectly good extraction were flagged partial
merely because the PDF lacked bookmarks, the professor would learn to ignore the flag and miss the
extractions that genuinely went wrong.

**Implications:** `title` is nullable on both `book_chapters` and `book_sections`, and
`has_detected_heading` is how callers ask whether a heading was real. `BookStructure.is_partial`
drives the status. The professor-facing pages show status, per-section confidence, the detection
method in words, and every warning.

---

## ADR-013 — Uploaded originals are retained, and validated before storage

**Status:** accepted — the rule stands. Since ADR-015 the retained file is the book JSON document
rather than a PDF, and "validated" now means the full schema check, so a rejected upload leaves
behind neither a file nor a row.

The uploaded file is written to `BOOK_UPLOAD_DIR` under a collision-free name and kept, with its
size and SHA-256 recorded. Validation — extension, size limit, and the `%PDF-` signature for PDFs
— happens **before** anything is stored or any book row is created.

**Why:** extraction quality will improve, and re-running it against the retained original is the
only way to benefit without asking the professor to upload a textbook again. Validating first
means a rejected upload leaves nothing behind: no orphan file, and no book row that looks like it
might work later.

**Implications:** `books` stores `stored_filename`, `file_size_bytes` and `checksum_sha256`.
Rejected uploads raise before `BookRepository.add`, and the route re-renders the Books page with
an inline error so the professor can correct and retry. Extraction *failures*, by contrast, do
create a book row: the file was valid enough to accept, so the failure belongs on that book's page
where it can be seen and explained.

---

## ADR-014 — Schema drift is reported at startup

**Status:** accepted

`init_db()` calls `verify_schema()`, which compares every mapped column against the live database
and raises `SchemaOutOfDateError` — naming the missing columns and the remedy — when they differ.

**Why:** `create_all` adds missing tables but never alters existing ones, so a database file
created before a model gained a column survives startup and then fails mid-request with a bare
"no such column". While there is no migration tool (ADR-008), the honest response is to detect the
drift immediately and say what to do about it.

**Implications:** this stage added columns to `books`, so any pre-existing local database must be
deleted and recreated; the error says so explicitly. This makes the absence of migrations visible
and self-correcting rather than a lurking failure, and it does not reduce the need for a real
migration tool before any deployment holds data worth keeping.

---

## ADR-015 — Book structure is declared by the input, never extracted by the application

**Status:** accepted (supersedes ADR-011)

The application imports **structured book JSON documents** and nothing else. A document states its
own chapters, sections, section text and page ranges; the application validates that document and
stores it. It performs no heading detection, no font-size comparison, no text segmentation and no
guessing of any kind. `.json` is the only accepted upload extension.

**Why:** heuristic extraction is not deterministic across books. Rules tuned on one textbook —
numbered-heading patterns, "larger than body text" thresholds, table-of-contents leader detection —
silently mis-segment the next book, and the failure is invisible because the output still looks
like a valid structure. Every downstream citation then points at a boundary the textbook does not
have. Making structure an input turns import into a total, reproducible function: the same JSON
always produces the same rows, and the fallible book-specific work moves to a producer whose
output can be inspected and corrected before it reaches the database.

**Implications:**

- `app/ingestion/schema.py` is the contract, and validation is strict: `extra="forbid"` so a
  misspelled key is an error rather than an ignored field; non-empty `text` required on every
  section; at least one section per chapter and one chapter per book; page ranges must not run
  backwards; `schema_version` is checked first so an old document reports a version problem rather
  than a pile of field errors.
- Removed: `app/ingestion/headings.py`, `pdf.py`, `text.py`, `assembly.py`, and `pypdf` as a
  dependency of any kind. `tests/test_boundaries.py` asserts they stay removed and that no PDF
  parser is imported, installed or declared (see ADR-016).
- `StructureSource` values now describe what the *producer* relied on (`pdf_outline`,
  `markdown_heading`, `manual`, `structured_json`, `producer_inferred`). A document may also state
  a unit's `confidence` explicitly, which is stored rather than re-derived.
- Section text is stored verbatim, including leading whitespace, because a section may open with an
  indented code listing. Only label fields are trimmed.
- `BookStatus` is `IMPORTED` or `PARTIAL`. There is no `FAILED`: validation precedes storage, so
  every book row in the database is one whose structure validated.

---

## ADR-016 — Producing a book document is out of scope for this repository

**Status:** accepted

This repository contains **no book conversion code at all** — no PDF parser, no EPUB or HTML
reader, no offline converter script. The professor supplies a valid book JSON document; the
application's entire responsibility is to validate it uncompromisingly and store it. `pypdf` is not
a dependency of any kind, and is not installed.

An earlier revision shipped `tools/pdf_to_book_json.py`, an outline-only PDF converter. It was
removed.

**Why:** any converter is book-specific in practice. A PDF-outline reader works on textbooks whose
publisher wrote bookmarks and fails on the rest; an EPUB reader needs different code again; a
scanned book needs OCR. Shipping one converter inside this repository would make it look like the
supported path, invite the next book to be forced through it, and pull book-specific maintenance
into the codebase that is supposed to be book-agnostic. Keeping the boundary at "a valid document
arrives" means this codebase has exactly one behaviour to get right, and it is testable without any
book at all.

**Implications:**

- The Books page documents the document shape and points at
  `docs/book_document_example.json`; it does not offer to convert anything.
- Uploading a `.pdf`, `.epub`, `.md`, `.txt` or `.html` is rejected with an explanation of what to
  supply instead — informative, but never a conversion attempt.
- `tests/test_boundaries.py` asserts that the deleted heuristic modules stay deleted, that nothing
  under `app/` mentions `pypdf`, `PdfReader`, `fitz`, `pdfplumber` or `pdfminer`, that no PDF parser
  is installed, and that none is declared in `pyproject.toml`. Reintroducing one now requires a
  deliberate, visible change.
- The `producer` field remains in the schema so a document can record what made it, for provenance
  only. The application never interprets it.
- Whoever writes a converter is responsible for declaring its own uncertainty: a guessed boundary
  must be `structure_source: "producer_inferred"`, which the application stores as LOW confidence
  and which makes the book `PARTIAL`.

---

## ADR-017 — The LLM boundary offers structured output only, over `httpx`

**Status:** superseded by ADR-020

`app/llm/` exposes exactly one operation: give it a JSON Schema, get back a dictionary that
satisfied it, or an error. There is no free-text completion API. Both providers are called with
plain HTTP through `httpx`, which is now a runtime dependency, rather than through a provider SDK.
Anthropic is called with a forced tool call whose `input_schema` is the caller's schema; OpenAI is
called with a strict `json_schema` response format.

**Why:** a text endpoint would invite exactly the thing this codebase already rejected for book
structure (ADR-015) — recovering structure by pattern-matching prose. Making the only available
call a schema-shaped one means every consumer parses into a strict Pydantic model or fails.
Choosing raw HTTP over an SDK keeps the second provider from becoming a second large dependency
tree, for perhaps thirty lines of saved code; `httpx` was already installed and is the client this
stack already uses.

**Implications:** `LLMRequestError` (provider unreachable or refusing) and
`MalformedModelOutputError` (call succeeded, content unusable) are separate types, because the
first is worth retrying and the second is not. Transport failures and 408/409/429/5xx are retried
once; a 4xx is not, since a rejected schema will be rejected again. Credentials travel in headers
only and never appear in a request body, a log line or an error page. `get_structured_client()`
raises `ConfigurationError` before any work starts, so an unconfigured run costs nothing.

---

## ADR-018 — Curriculum is derived in two LLM stages, then checked deterministically

**Status:** superseded by ADR-021

A proposed Topic → Subtopic curriculum is derived from the imported books by two separate LLM
stages, followed by deterministic assembly and validation that never consults a model:

1. **Stage A** (`app/curriculum/extraction.py`), once per instructional section: what the section
   teaches, and which assessable concepts it introduces, each with a definition and verbatim
   supporting excerpts.
2. **Stage B** (`app/curriculum/normalization.py`), once over every candidate from every book:
   which candidates are the same skill, under one normalised name, with a one-sentence auditable
   reason.

Everything after Stage B — checking that the ids returned are ids that were sent, merging groups
that normalised to the same name, assigning identifiers, ordering, attaching evidence, and the
structural checks in `app/curriculum/checks.py` — is deterministic.

**Why:** the professor should not have to hand-author a complete knowledge-component model, but
they must be able to audit the one they are given. Splitting judgement from bookkeeping is what
makes that possible: the model's judgement is unrepeatable, so the surrounding accounting must not
be. Two stages rather than one because equivalence across books cannot be judged from inside a
single section — the section does not know how other books word the same skill.

**Implications:**

- **Granularity is a first-class constraint, not a prompt suggestion.** A proposed subtopic must be
  something a student can practise, a professor can assess with several different questions, and
  the adaptive engine can track a weakness against. Term extraction is explicitly not the task: a
  glossary makes a useless weakness model, because weakness spread over hundreds of micro-concepts
  never accumulates enough evidence to steer selection. `MAX_CONCEPTS_PER_SECTION` enforces a
  ceiling in the schema, so a model that ignores the instruction fails validation.
- **Every subtopic is traceable.** `subtopic_evidence` records the book, section, the label that
  book used, and representative excerpts. A subtopic with no supporting section fails the checks.
- **Stable ids are derived from source material, never from display names**
  (`app/curriculum/stable_ids.py`): the candidate labels the books used, the candidate topic
  labels, and a fingerprint of each supporting section's position in its book. A professor renaming
  a subtopic must not detach its evidence or, later, reset a student's measured weakness for that
  skill. Known limitation: moving a subtopic between topics, or re-running over a different set of
  books, does change its id — identity is defined by the source material it was derived from.
- **The proposal is assembled and checked in full before a row is written**, as ingestion does with
  book documents. A failed run leaves no half-built curriculum.
- **Nothing is dropped in silence.** Sections skipped by `CURRICULUM_MAX_SECTIONS`, sections
  truncated to the analysis context budget, a section whose analysis failed, and candidates Stage B
  did not place are all recorded as warnings on the version and shown to the professor. By
  contrast, an id the model invented or assigned twice fails the run: that is the answer failing to
  refer to the question, not a judgement call.
- **Proposing is not approving.** The version is written `PROPOSED`, every topic and subtopic is
  `PROPOSED`, and question generation still requires an approved version (ADR-002). Review, editing
  and approval are not implemented yet.
- Stage A is one call per section, so a whole-textbook run is slow and costs real money;
  `CURRICULUM_MAX_SECTIONS` bounds it. Stage B is a single call over every candidate, so a very
  large book set will eventually strain its context window — the point at which that becomes a
  problem needs a batching design, not a silent truncation.

---

## ADR-019 — OpenRouter is a first-class provider, used to reach DeepSeek

**Status:** superseded by ADR-020

`LLM_PROVIDER` accepts `openrouter` alongside `anthropic`, `openai` and `none`, and the default
local configuration is OpenRouter routed to `deepseek/deepseek-chat`. OpenRouter speaks OpenAI's
chat-completions wire format, so `OpenAIStructuredClient` and `OpenRouterStructuredClient` are now
two thin subclasses of a shared `OpenAICompatibleClient`; only the default endpoint, the provenance
label and a few provider-specific fields differ.

**Why not just set `LLM_PROVIDER=openai` with `LLM_BASE_URL=https://openrouter.ai/api/v1`:** that
works on the wire but hides three differences the application has to get right. OpenRouter's model
names are namespaced (`deepseek/deepseek-chat`), so provenance recorded as `openai/...` would name
the wrong service on every curriculum version. OpenRouter routes one model name to whichever
upstream provider is available, and they do not all enforce a JSON Schema — so the request must
carry `provider.require_parameters: true`, or a reply can come back as prose from a route that
treated `response_format` as a suggestion. And because the input here is a professor's textbook
content, the request also asks for `provider.data_collection: deny` so routing avoids upstreams
that retain it for training. None of that is expressible as a base-URL override.

**Implications:**

- Structured output stays a routing constraint rather than a hope; a route that cannot honour the
  schema is not used, instead of being paid for and then rejected as malformed output.
- `to_strict_schema()` is applied to every OpenAI-compatible request. Strict mode refuses an object
  schema whose `required` array omits any property, and Pydantic omits fields that have defaults —
  `SectionAnalysis.concepts` is the one that matters, so Stage A was being refused with an HTTP 400
  before the model ever saw it. Listing every property as required only means the model must answer
  `"concepts": []` explicitly; `parse_structured` remains the authority on every other constraint,
  and nothing is relaxed.
- Model choice is a configuration concern, not a code one. `deepseek/deepseek-chat` is the default
  because it is inexpensive and non-reasoning, so the whole of `LLM_MAX_OUTPUT_TOKENS` goes to the
  answer. A reasoning route such as `deepseek/deepseek-r1` spends part of that budget on hidden
  reasoning tokens and needs the budget raised before a full Stage B reply will fit.
- Attribution headers (`HTTP-Referer`, `X-Title`) are sent because OpenRouter asks for them. They
  carry no credential, and the API key still travels in the `authorization` header only.

---

## ADR-020 — Instructor over OpenRouter owns structured LLM calls

**Status:** accepted

`app/llm/` exposes one operation: pass a Pydantic model type, receive a validated
instance (or an error). Transport is OpenRouter via the OpenAI SDK, wrapped by
Instructor (`Mode.JSON`). Direct Anthropic/OpenAI providers and hand-rolled
`httpx` request builders are removed. Model choice is `LLM_MODEL`
(default `deepseek/deepseek-chat`).

**Why:** maintaining provider wire formats (tools vs strict json_schema,
`to_strict_schema`) cost more than it saved. Instructor provides structured
output; OpenRouter provides one endpoint for DeepSeek and future routes.
Validation-repair retries stay off (`max_retries=0`) so bad answers surface as
`MalformedModelOutputError` rather than being silently re-prompted.

**Implications:**

- `LLM_PROVIDER` is `openrouter` or `none` only.
- Every request sends `provider.data_collection: deny`. Do not set
  `require_parameters` — DeepSeek routes would disappear.
- `LLMRequestError` vs `MalformedModelOutputError` remain distinct.
- Callers depend on `StructuredLLMClient`, never on Instructor or OpenAI types.

**Amended by ADR-030** for asynchronous work only. A batch job is submitted now
and collected up to 24 hours later, so there is no call for Instructor to wrap:
`app/llm/batch.py` builds those request bodies by hand. The provider is
unchanged — still OpenRouter, still one credential, still
`provider.data_collection: deny` — and every synchronous call still goes through
Instructor. Batch jobs live under `/api/beta/batches`, not `/api/v1`.

---

## ADR-021 — Curriculum comes from fixed taxonomy uploads

**Status:** accepted

Professors provide a strict JSON Topic → Subtopic taxonomy. A valid upload is persisted as an
approved curriculum version; an invalid upload writes nothing. The application does not propose
curriculum from books or through an LLM.

**Why:** the fixed taxonomy is the intended adaptive knowledge-component model. Keeping a second,
LLM-derived route creates competing definitions of curriculum and leaves an expensive proposal
path available even though its output is no longer part of the product workflow.

**Implications:**

- The former Stage A/B extraction, normalization, draft assembly and structural-check modules are
  deleted, along with their configuration limits and proposal-specific error.
- `app/curriculum/` exports taxonomy import, schema version and display decoders only.
- A valid upload is written as **APPROVED** immediately; question generation and the UI treat the
  latest approved version as authoritative (ADR-002).
- Stable ids are assigned from topic and subtopic names at import (`app/curriculum/taxonomy_ids.py`)
  and survive later display-name edits.
- Uploaded taxonomies do not require textbook evidence, candidate labels, grouping rationales or
  model metadata.
- Existing LLM-generated database rows remain renderable; the display decoders tolerate null or
  malformed legacy metadata without restoring any generation capability.
- Taxonomy pages do not imply that uploaded subtopics contain textbook evidence, grouping
  rationales or model metadata.
- `app/llm/` remains because structured LLM access will be used by question generation.

---

## ADR-022 — Base questions are generated section-first as typed specifications

**Status:** accepted

Cold-start question generation resolves a `QuestionSpec` before making an LLM request. The spec
must name an approved curriculum version, one topic, one or more subtopics belonging to that
topic, a difficulty, a question type, and exactly one source section. A base-generation request
with several selected sections is therefore expanded into one independently validated spec and one
generated question per section.

**Why:** generation needs a stable, auditable contract shared by the base generator and future
personalized generators. Grounding a question in one instructional section keeps its source
citation meaningful and prevents a later invalid selection from producing a partially grounded
batch. It also makes the cold-start path deterministic around the LLM boundary: all database
relationships are checked before the first model call.

**Implications:**

- `QuestionType` describes the assessment format (multiple choice, true/false, output prediction,
  code completion, debugging, Parsons, or coding). `QuestionKind` remains a separate scoring
  classification: naturally discrete formats score `0` or `100`, while programming formats are
  testable programs. The type-to-kind mapping is fixed in `app/generation/schemas.py`.
- Each type has its own strict Pydantic response model. The model output is retained in
  `questions.content_json` with its source citation and model provenance, while the stable
  `prompt`, `reference_solution`, and `tests` columns remain available to existing review and
  adaptive paths.
- The section-first base generator is identified as `base@1` on every persisted question. A
  future personalized generator must use the same `QuestionSpec` contract and a distinct,
  versioned descriptor (ADR-005).
- `GenerationService` validates all selected sections before it calls the LLM, persists each
  generated question, and commits only after the batch succeeds. A model or provider failure does
  not claim that generation succeeded.
- The professor workflow is: import a book JSON document and taxonomy JSON, open `/questions`,
  choose a book, then select topic, subtopic, difficulty, type, and one or more sections. The
  generated question detail shows its prompt, typed content, answer/tests when applicable,
  curriculum, difficulty, type, generator, and source citation.
- Automatic validation is implemented (ADR-023). Professor review writes, personalization, and
  database migrations remain deferred. Existing local SQLite databases that predate
  question-generation columns must be recreated until migrations are introduced (ADR-008 and
  ADR-014).

---

## ADR-023 — Local deterministic validation uses an isolated subprocess runner

**Status:** accepted

Executable question checks use a hybrid test shape: each case may provide standard input, expected
standard output, an assertion, or both output and an assertion. The local runner writes generated
Python to a temporary directory and invokes the current interpreter with `-I`, a minimal
environment, captured output, and a configured timeout.

**Why:** syntax checks alone cannot establish that expected output is correct or that a reference
solution passes its own tests. A bounded subprocess makes those deterministic behaviors
reproducible while keeping execution failure and timeout separate from the web process. Validation
does not use an LLM: deterministic runtime and structural evidence remains the authority required
by ADR-004.

**Implications:** every generated question is validated before its generation transaction commits.
The complete `QuestionValidationReport` is stored on the question, and its deterministic result
sets the question's validation status. The question detail page renders the stored report in a
**Deterministic checks** panel, including failure evidence when available.

This runner is local research-prototype isolation, not multi-tenant security isolation. `-I`, a
temporary working directory, and a timeout reduce accidental interference, but generated code can
still reach the filesystem and other same-user process capabilities in theory. Untrusted
multi-tenant execution requires a stronger sandbox outside this design.

---

## ADR-024 — Advisory structured LLM pedagogical evaluation supplements deterministic validation

**Status:** accepted

After deterministic validation completes, every generated question receives a structured LLM
pedagogical evaluation stored in `pedagogical_eval_json`. The evaluation records the judge model,
rubric version, and timestamp alongside per-dimension scores and rationales. When deterministic
validation fails, `GenerationService` skips the judge and stores a `skipped` evaluation; the judge
never overrides a failed deterministic check (ADR-004).

**Why:** deterministic checks catch invalid Python, broken tests, and incorrect expected output,
but they cannot assess pedagogical quality — clarity, alignment with source material, difficulty
appropriateness, or whether a question teaches the intended concept. A separate advisory judge
gives professors structured feedback without conflating runtime correctness with instructional
value.

**Implications:** `app/evaluation/` owns the rubric, schema, and `PedagogicalJudge` service.
`app/validation/` remains LLM-free (ADR-023). Individual dimension results are the primary
evaluation output; the overall advisory score is an unweighted arithmetic mean of applicable
dimension scores, provided as a summary only. A completed or glowing pedagogical evaluation
cannot change a failed deterministic result to passed; an `error` evaluation cannot fail a question
that passed deterministic checks. The question detail page renders deterministic checks and LLM
pedagogical evaluation in separate panels.

---

## ADR-025 — Retrieval-first personalization with dual stores and soft activation

**Status:** superseded by ADR-033

Professor personalization is **retrieval-first**: at generation time the personalized generator
(`personalized-context@1`) augments the same section-first base prompt with (a) ranked
professor-reviewed examples and (b) active preference statements. It does **not** replace the
base generator (`base@1`), rewrite the base prompt contract, or run a separate optimization loop.

**Dual stores**

- **Review history** — append-only `ProfessorReviewRow` records (approve / reject / edit) are the
  authoritative source of examples. Reviews are never mutated when preferences are refreshed.
- **Preference statements** — `PreferenceStatementRow` holds inferred rules extracted from that
  history. Professors refresh manually, then confirm, correct, or remove individual statements.

**Retrieval**

- Up to 200 recent reviews are scored per request. Final rank combines normalized metadata
  (subtopic/topic match, question type, difficulty adjacency, decision weight, recency) at weight
  **0.6** with cosine similarity of review embeddings to the current generation query at weight
  **0.4**.
- Budgets: up to **4** approved/edited examples and **2** rejected examples; minimum score floor
  **0.05**. Embeddings are cached in `ReviewEmbeddingRow` keyed by review and content hash.
- Up to **5** preference statements with confidence ≥ **0.35** (soft floor) are included in the
  prompt. If retrieval and preferences both yield nothing, the prompt stays base-like — only the
  style/pedagogy disclaimer is added.

**Preference learning**

- On manual **Refresh preferences**, recent reviews are serialized and sent through Instructor
  structured extraction. A candidate rule requires **≥ 2** supporting review ids; single-evidence
  rules are dropped. Confidence is derived from evidence count; professor **confirm** boosts it.
- No automatic refresh on every review; no student data; no GEPA or other offline generator
  optimization in this repository.

**Generator identity and pipeline**

- Base: `base@1` via `BaseQuestionGenerator`. Personalized:
  `personalized-context@1` via `PersonalizedContextGenerator`.
- Selection is explicit (`generator="base"` | `"personalized"`) on
  `GenerationService.generate_for_sections`; the UI drives the flag.
- Personalized questions reuse the same deterministic validation and advisory pedagogical judge
  as base questions. `personalization_context_json` on each question records
  `preference_ids`, `retrieved_review_ids`, `profile_version`, and `generator` for transparency.

**Why:** retrieval over concrete reviewed examples is traceable and conservative — the professor
can see which reviews and preferences influenced a question. Separating history from inferred
statements lets the system learn without overwriting feedback. Soft activation avoids blocking
personalized generation when signal is thin while keeping weak rules out of the prompt. Keeping
`base@1` unchanged preserves A/B comparison and avoids silent generator swaps (ADR-005).

**Implications:** `app/personalization/` owns retrieval, embeddings, preference extraction,
refresh/confirm/correct/remove, and `PersonalizedContextGenerator`. `app/generation/` owns
`GenerationService` selection and the base generator. `app/personalization/` must not import
`app/adaptive/` (ADR-001). Future generator optimization (including any GEPA-style procedure) is
out of scope until explicitly requested; it would be a new ADR and a new generator version, not an
in-place change to `personalized-context@1`.

---

## ADR-026 — JSON and enum columns decode themselves

**Status:** accepted

Sixteen columns hold JSON, and eighteen hold an enum. Both were plain
`Text`/`String` columns that every reader decoded for itself, so `json.loads`
plus `isinstance` guards were repeated at each call site and the copies were
free to disagree. `app/persistence/types.py` moves that work into the column:

- `JsonObject` / `JsonList` — a `dict | None` / `list`;
- `PydanticObject(Model)` / `PydanticList(Model)` — validated model instances;
- `EnumList(Enum)` — a list of members;
- `StrEnumType(Enum)` — one member.

The Python attribute is named for what it holds (`question.content`,
`review.reasons`) while `mapped_column`'s first positional argument pins the
original database column name (`content_json`, `reasons_json`).

**Why:** decoding belongs to the thing that encoded it. The duplicated version
had already drifted — `MultipleChoiceDraft` accepts duplicate options while
`_multiple_choice` rejects them — and `Mapped[SomeEnum]` backed by `String`
returned the member on a constructed row but a bare `str` on a loaded one, so
callers had grown `hasattr(value, "value")` guards to survive both.

`TypeDecorator` over `Text`/`String` rather than `sqlalchemy.JSON` keeps the
stored text and the emitted DDL byte-identical, so an existing database file
keeps working. That matters while there is still no migration tool (ADR-008):
altering column types would mean "delete your database", and professor reviews
are append-only history that must not be deleted.

**Implications:**

- Tolerance policy lives in one place: an unreadable *display* value yields
  `None`/`[]` and logs a warning, because a bad stored value must not break a
  page the professor came to read. An unrecognised **scalar enum** value raises
  instead — that is a schema/code mismatch, and naming it beats rendering
  around it (same spirit as `verify_schema`).
- Mutation is not tracked. Assign a new value; mutating a returned `list`,
  `dict` or model in place will not persist.
- `app/persistence/` still must not import a subsystem, so columns whose shape
  is owned by one (`pedagogical_eval`, curriculum `extraction_metadata` and
  `warnings`) stay `JsonObject`/`JsonList` and the subsystem validates them.
- Removed as redundant: `encode_reasons`/`decode_reasons`,
  `encode_changed_fields`/`decode_changed_fields`, `encode_review_ids`/
  `decode_review_ids`, `encode_warnings`/`decode_warnings`, `decode_json_list`,
  `load_content`, and the local `_decode_json`/`_decode_object` helpers in
  `app/validation/shared.py` and `app/evaluation/service.py`.

---

## ADR-027 — The JSON API is the single implementation; pages call it

**Status:** accepted

Every professor capability is exposed as JSON under `/api`, and
`app/web/routes/pages.py` calls those same handler functions rather than
repeating their work. A page's remaining job is to pick a template, hand it
display objects, and turn a raised `AdaptiveTrainerError` into an inline banner
instead of a whole error page.

**Why:** before this change `/api` held one endpoint (`/api/health`) and every
professor action lived only in an HTML form-post route. A JSON client — the
planned React UI, a script, a test — could not upload a book, generate a
question, or record a review at all. Adding a parallel set of API routes would
have created two implementations of each capability that were free to drift; a
validation rule fixed in one would silently not apply to the other.

**How the delegation works**

- Handlers are plain functions. FastAPI resolves `DbSession` when it serves a
  request; the page routes pass a session in directly. There is no internal HTTP
  call, no second transaction and no extra serialisation hop.
- Errors are raised, not returned. The handlers in `app/errors.py` already
  render an `AdaptiveTrainerError` as JSON for `/api` paths and as an HTML error
  page elsewhere, so one raise serves both surfaces.
- Writes commit inside the API handler (or inside the service it calls, for
  preferences) and roll back before re-raising, so a rejected upload leaves no
  partial state on either surface.

**What is deliberately not shared**

Read paths still pass ORM rows and domain objects to Jinja. The templates call
`display_title()` and `citation()`, which the response models do not carry —
mirroring those methods into the JSON contract would put presentation logic in
the API, and rewriting twelve templates to consume response models would be a
large change with no benefit to a JSON client. The duplication left behind is a
single repository call per page.

**Response models are a contract, not a mirror.** `app/web/routes/api/schemas.py`
builds every response through an explicit `from_row` constructor rather than
`from_attributes` over a mapped class, so renaming a column cannot silently
change a shape a client depends on.

**Implications:**

- `app/web/routes/api/` is a package: `schemas.py` plus one module per resource
  (`system`, `books`, `curriculum`, `questions`, `feedback`, `preferences`).
- Tests that need to intercept generation or preference refresh must patch the
  API module that imports the symbol (`app.web.routes.api.questions`,
  `app.web.routes.api.preferences`), not `pages`.
- `POST /api/questions/generate` resolves the approved curriculum id *before*
  constructing `GenerationService`, so a missing curriculum reports that fixable
  problem rather than the LLM-configuration error the constructor would raise
  first.
- `GET /api/config` publishes the enum vocabularies (difficulties, question
  types, rejection reasons with their labels, generators) so a client never
  hard-codes them.
- The API mirrors current capability only. Filtering, batch generation and a
  review queue are not part of it yet.

---

## ADR-028 — CORS is configuration, with an explicit origin allow-list

**Status:** accepted

The application enables `CORSMiddleware` when `CORS_ALLOW_ORIGINS` names at least one origin, so a
React front end served from its own host can call `/api`. The default is the two React development
server origins (`http://localhost:5173`, `http://localhost:3000`); an empty value disables CORS
entirely.

**Why:** the JSON API is meant to serve a browser client (ADR-027), and a browser refuses a
cross-origin call without these headers. The allow-list is configuration rather than a hard-coded
constant because the production origin is not known here, and it is an explicit list rather than
`*` because credentials are allowed — a wildcard origin plus credentials is exactly the
combination that makes any site able to act as a logged-in user.

**Implications:**

- The middleware is added *after* `RequestLoggingMiddleware`, which makes it the outermost layer,
  so an error response still carries the CORS headers. Without that the browser reports a CORS
  failure and the client never sees the status or the JSON error body the API actually returned.
- `CORS_ALLOW_ORIGINS` is read as a comma-separated list, not JSON, so the field is annotated with
  pydantic-settings' `NoDecode` and split by a validator. Trailing slashes are stripped: an origin
  header never carries one and `http://localhost:3000/` would silently never match.
- Methods and request headers are allowed wholesale. Narrowing them buys nothing while every
  professor capability is unauthenticated; when authentication arrives, that is the point to
  revisit both this and `allow_credentials`.

---

## ADR-029 — Judge calibration is measured against the first professor review

**Status:** accepted

`GET /api/calibration/results` reports how often the advisory pedagogical judge (ADR-024) agreed
with the professor, over questions that already carry both a stored evaluation and at least one
review. Both verdicts are projected onto one two-valued label in `app/calibration/`: the judge's
`strong` band means ACCEPT and `adequate` / `weak` / `uncertain` mean NEEDS_REVIEW, while the
professor's `approve` means ACCEPT and `edit` / `reject` mean NEEDS_REVIEW. The endpoint returns
`n`, `judge_accept_count`, `agreement`, `auto_accept_precision` and `unsafe_auto_accept_rate`.

**Why:** the judge is advisory precisely because nobody has measured it. Deciding whether it could
ever pre-screen questions needs a number drawn from data the professor already produced, not a new
labelling exercise — so calibration reads existing rows only, and stores nothing.

**Implications:**

- **The *first* review of a question is the one compared, never the latest.** The judge scored the
  question *as generated*; an edit-then-approve pair means the generated question was not usable,
  so counting the later approval would credit the judge for an outcome the professor's own edit
  produced. Reviews are append-only (ADR-006), which is what makes the first one recoverable.
- **Only `strong` counts as a judge ACCEPT.** Auto-acceptance is the decision being measured, so
  the accept bucket must hold exactly the questions that would have skipped review, not every
  question the judge tolerated.
- **`skipped` and `error` evaluations, and any evaluation not `COMPLETED`, are excluded** rather
  than counted as a wrong answer: the judge made no prediction there. `uncertain` *is* a
  prediction — the judge ran and declined to vouch — so it counts as NEEDS_REVIEW.
- **A stored evaluation that no longer validates is skipped, with a warning logged.** Rubric and
  schema versions change; an old blob is missing data, not evidence of inaccuracy, and failing the
  whole endpoint over one stale row would hide the figure the professor asked for.
- **Every rate is `null` when its denominator is zero.** A fresh database reported as `0.0` reads
  as a judge that agrees with nobody rather than as an absent measurement.
- No new table or column: the query joins `questions.pedagogical_eval_json` to
  `professor_reviews`, eager-loading reviews so the report costs two queries regardless of size.
- Deliberately out of scope for now: breakdowns (by difficulty, question type, generator, rubric
  version), a review queue ordered by judge confidence, and any automation mode that would act on
  these figures. Acting on a rate before it is stable is how an unvalidated judge quietly becomes
  the approver.

---

## ADR-030 — Judge re-runs are bulk, asynchronous and manually collected; every evaluation is kept

**Status:** accepted

The pedagogical judge (ADR-024) ran in exactly one place: once per question, inside
`GenerationService.generate_*`, writing its answer to `questions.pedagogical_eval_json`. There was
no way to re-judge an existing question, and no way to have re-judged one without destroying what
the judge said the first time.

Two things change. **Every evaluation is now retained** in `question_evaluations`, an append-only
history keyed by question and run. And **the whole eligible bank can be re-judged in one go**, as
an asynchronous provider batch job recorded in `judge_batch_runs`.

`questions.pedagogical_eval_json` still holds the *current* evaluation and is still what the
question detail page, the API response and calibration read. History is added beside that column,
not in place of it, so no existing reader changes.

**Why a batch job rather than a loop of synchronous calls:** OpenRouter prices batch requests at
roughly half the synchronous rate and this is the one operation that is inherently bulk. The
trade-off is real and worth naming: on today's seven-question bank the saving is cents and a
synchronous loop would finish in under a minute, so this machinery does not pay for itself yet. It
pays at hundreds of questions per run, which is the scale a re-run exists for — re-judging after a
rubric change, or measuring a new model against the bank.

**Transport (amends ADR-020, does not overturn it).** ADR-020 says Instructor over OpenRouter owns
structured LLM calls. That still holds for every synchronous call. It cannot hold here: a batch job
is submitted now and collected up to 24 hours later, so there is no call for Instructor to wrap.
`app/llm/batch.py` therefore builds request bodies and parses responses by hand.

What does *not* change is the provider: this is still OpenRouter, still the same credential,
still `provider.data_collection: deny` on every request. No direct-provider path was added and
`LLM_PROVIDER` is still `openrouter` or `none`. The batch API simply lives at a different path —
`/api/beta/batches`, not `/api/v1` — and takes its requests inline rather than as an uploaded
JSONL file.

The rubric is **not** forked. `build_judge_prompts` in `app/evaluation/service.py` is the one place
both transports get their system and user prompts, and the response schema is
`JudgeModelResponse.model_json_schema()`. Two copies of the rubric would be free to drift, and a
re-run would then be answering a different question from the one the stored evaluation answered.

**Structured output is requested as `json_object`, not as a strict `json_schema`.** The first real
submission (`batch-1786508645`, six requests) was rejected upstream on every request with
*"'additionalProperties' is required to be supplied and to be false"*: OpenAI's strict mode demands
`additionalProperties: false` on every object and every property listed as required, and a Pydantic
`model_json_schema()` provides neither. Rewriting the schema into one provider's strict dialect is
precisely the wire-format maintenance ADR-020 deleted, so the batch path instead asks for
`{"type": "json_object"}` and states the schema in the system message — byte for byte what
Instructor's `Mode.JSON` does on the synchronous path, which has worked against this model since
ADR-024. An answer that still does not fit the schema costs one question an `error` evaluation at
ingest, not the batch.

**Implications:**

- **`app/llm/batch.py` knows nothing about evaluation.** `app.llm` sits below the subsystems, so it
  takes prompts and a JSON schema as arguments rather than importing `app.evaluation`. It is a
  transport, not a judge.
- **Eligibility is ADR-024's rule, not a new one.** A re-run excludes any question whose
  `validation_report` is absent or not `passed`, because the judge never ran on those. Bulk
  re-running must not quietly extend the judge's reach past deterministic validation.
- **The backfill runs once, before the first submission.** Evaluations recorded before this table
  existed are real judge output; each gets a history row under trigger `generation` with its
  *stored* `created_at` preserved, so history stays ordered by when the judge actually spoke. The
  set is defined as "current evaluation with no history row", which is what makes a second pass a
  no-op without a marker.
- **Collection is manual and idempotent.** There is no scheduler in this repository and this does
  not add one: `POST /api/evaluation/batch-runs/{run_id}/poll` is how results arrive. Re-polling a
  finished run writes nothing and reports `already_recorded`, so the professor need not remember
  whether they already pressed the button. The unique constraint on `(run_id, question_id)` is what
  guarantees that rather than a convention.
- **One malformed line costs one evaluation, not the run.** A result that cannot be parsed becomes
  an `error` evaluation for that question and ingest continues; the transaction commits per result.
- **A failed evaluation is retained in history but does not become the current one.** When an
  `error` or `skipped` evaluation arrives for a question that already carries a `completed` one,
  the history row is written and `pedagogical_eval_json` is left alone. ADR-024 already holds that
  an `error` evaluation cannot fail a question that passed deterministic checks; the same reasoning
  applies to the current pointer, because a re-run that never reached the model says nothing about
  the question. Without this rule the rejected batch above blanked all six stored judgements at
  once — recoverable from history, but every question read as unjudged until it was. The next
  successful re-run still takes over, and a question with nothing better still shows the failure.
- **A run may be several provider jobs.** A bank over the per-job cap is split at submission, and
  the jobs share one run id, so the professor sees one re-run. A run is `completed` only when every
  one of its jobs is — reporting completion while part of the bank went unjudged would be a false
  statement about coverage. A job the provider `cancelled` is recorded as `failed` with the
  cancellation in `error_detail`; there is no separate cancelled state to show.
- **Re-ingesting changes past calibration figures retroactively.** ADR-029 reads
  `questions.pedagogical_eval_json`, so a question whose current evaluation a re-run replaced is
  measured against the *new* one. The reported agreement rate can therefore move without a single
  professor review changing. What is untouched is the review side: reviews are append-only
  (ADR-006) and the first-review rule of ADR-029 still selects the same review it always did. A
  future breakdown by rubric version is the honest fix; pinning calibration to a particular run is
  deliberately not attempted here.
- **The denormalised columns on `question_evaluations` are plain strings.** `eval_status`,
  `advisory_status`, `judge_model` and `rubric_version` are copies of values inside `evaluation`,
  kept so a run can be summarised without decoding every blob. They are not mapped enums because
  their vocabularies belong to `app.evaluation`, which persistence must not import (ADR-026).
- **Stored blobs that no longer validate are still returned.** The history endpoint publishes the
  raw `evaluation` object plus the summary columns rather than a parsed `PedagogicalEvaluation`,
  because a row written under an older rubric is the record this table exists to keep — the same
  policy ADR-029 applies when it skips such a row for measurement.
- **Off by default.** `JUDGE_BATCH_ENABLED` is `false`: a run costs real money and completes over
  hours, so it is opted into rather than discovered.
- **Deliberately out of scope:** scheduling, automatic retry of failed lines, cancelling a
  submitted run, and any use of re-run output to change a question's status. The judge stays
  advisory (ADR-024).

## ADR-031 — The generator classifies its own question, and four judges check it

**Status:** accepted. Supersedes the scoring parts of ADR-024 and the label mapping of ADR-029.

**Context.** The advisory judge produced ten rubric dimensions, each scored 1–5 with a confidence
and a rationale, averaged into one number and bucketed into strong / adequate / weak / uncertain.
Two problems. The scores were not actionable: a professor reading "difficulty_alignment: 3/5"
still had to decide what to do about it, and the number could not be compared with anything the
professor themselves recorded. And the judge and the professor spoke different languages — an
advisory band on one side, approve / edit / reject with structured reasons on the other — so
calibration could only compare them by projecting both onto a two-valued label.

Separately, generation required the professor to pick the topic and subtopic before the model ran.
That put the classification decision on the person with the least information about what the chunk
could actually support, and it made the "is this tagged right?" question unanswerable, because the
tag was the professor's own.

**Decision.**

- **The generator classifies its own question.** The professor selects a chunk, a difficulty and a
  question type. The whole approved taxonomy goes into the prompt and the model returns `topic_id`
  and `subtopic_ids` alongside the question. `QuestionSpec` no longer carries a taxonomy;
  `resolve_claimed_taxonomy` validates the model's claim *after* the call, against the same
  approved tree the professor's ids used to be checked against.
- **A question claims one topic and up to `MAX_CLAIMED_SUBTOPICS` of its subtopics.** Stored in a
  `question_subtopics` join table, replacing the single `questions.subtopic_id` column. A question
  spread across two topics is refused: it would have no single home in the taxonomy, and the
  adaptive engine could not decide whose weakness its score updates. An invalid claim fails the
  generation rather than being repaired — guessing which subtopic the model meant would put an
  invented tag on a question and hide the miss from the very judge that exists to catch it.
  *Superseded by ADR-032: the claim is still never silently repaired, but it is now retried with the
  violation stated, and the question is kept either way rather than the run being discarded.*
- **Four judges, one model call each**, replacing the ten-dimension rubric: `issues` (which known
  problems the question has, drawn from the professor's own `RejectionReason` vocabulary, plus a
  free-text `custom_issue`), `subtopic` (the topic and subtopics it would assign), `difficulty`
  (the level it would assign), and `generatability` (whether the chunk could support the request at
  all). Separate calls because a single reviewer asked four unrelated questions at once lets a
  strong opinion on one bleed into the others, and one malformed answer costs all four.
- **Judges return values, not verdicts.** `passed` is derived by comparing the judge's answer with
  what the generator claimed. Three of the four therefore give the professor something to act on —
  the subtopic to use instead, the difficulty it really is — rather than a score to interpret.
- **The generatability judge never sees the question.** Its subject is the source material, and
  knowing that a question already exists is exactly the bias that would stop it saying "this chunk
  could not support one."
- **The gate is a count.** Four passes → `approved`, none → `reject`, anything between →
  `needs_review`. No fifth model call: a derived gate cannot contradict its own inputs. It is
  `None` unless all four judges answered, because a gate derived from three would read as a verdict
  on four. It remains advisory — the professor's `ReviewDecision` is the authority.
- **A failed judge never withholds a question.** It is recorded as an absent measurement, the
  evaluation lands as `partial`, and the question reaches the review queue with whatever came back.
  This extends ADR-024's rule that an advisory failure is not a verdict.
- **Calibration compares like with like.** `judge_label` reads `gate == approved`; the auto-accept
  figures of ADR-029 are unchanged in meaning. Added beside them: per-metric agreement, and
  confusion tables for subtopic and difficulty. These are possible only because both sides now draw
  from one vocabulary. A professor who did not cite a metric's reason is read as not objecting to
  it — they had the code available and chose not to use it. `generatability` has no professor
  counterpart and is deliberately not given a proxy one.
- **Personalization retrieval re-keys on the chunk.** `retrieve_examples` scored candidates by
  shared subtopic and topic; neither exists before generation now. It scores by source proximity
  instead — same section, then same chapter — and builds its embedding query from the section text,
  citation, type and difficulty.

**Consequences.**

- Evaluation costs four model calls per question instead of one, and four times the latency at
  generation time, since the structured client is synchronous. The batch path submits one job per
  metric (a provider job carries a single response schema) and regroups the four result lines per
  question at ingest; a question is recorded only once all four arrive, or once the run has ended.
- `RUBRIC_VERSION` becomes `question-metrics@1`. Existing evaluations were discarded rather than
  migrated: they were unannotated development data, and the annotation pass that gives the
  calibration figures meaning starts from this rubric.
- `reject` requires all four metrics to fail, so it will be rare in practice. This is intended:
  the professor sees everything and rejects manually; the gate is a hint, not a filter.

---

## ADR-032 — A rejected taxonomy claim is retried and kept, never discarded

**Status:** accepted. Supersedes the invalid-claim bullet of ADR-031.

**Context.** ADR-031 made an invalid taxonomy claim fail the generation. In practice that decision
destroyed work that had already been paid for. `resolve_claimed_taxonomy` raised, the exception
propagated through `GenerationService` to the API route, and the route's `session.rollback()`
discarded the **whole batch** — so one misclassified question threw away every question generated
before it in the same run. Measured on a three-section run: three model calls spent, zero questions
kept.

It also made the generator's accuracy unobservable. The defective question was never stored, so
nothing recorded how often the model tags across two topics, which subtopic pairs it confuses, or
whether a restatement would have fixed it. The one artefact that could answer those questions was
the one artefact being thrown away.

**Decision.**

- **Every generated question is stored, valid claim or not.** A question whose claim was rejected is
  persisted, marked `validation_failed`, and carries the violation and the claim verbatim.
- **A defective question is retried with the defect stated**, up to `MAX_GENERATION_ATTEMPTS` = 3
  generation calls per section: the first attempt plus two corrections. There is a cap because a
  model that has failed the same check twice is not converging, and an uncapped loop would spend a
  professor's budget on one section.
- **Three kinds of defect trigger the retry, and they are treated alike**: a refused taxonomy claim,
  a failed deterministic check from `app.validation`, and a reply that could not be read as a
  question at all. They cost the same thing — a call spent for a question that cannot be used — so
  they earn the same response. Validation therefore runs *inside* the generation loop; the validator
  is injected into the generator rather than imported, so `app.generation` still does not depend on
  `app.validation`.
- **A malformed reply is retried, and recorded.** Observed in production: the provider returned the
  JSON *schema* of the draft instead of an instance, and because `max_retries=0` (ADR-020) that one
  reply ended the whole generation. ADR-020's objection is to bad answers being **silently**
  re-prompted, so the attempt is written onto the question with `malformed` set and no claim, where
  it can be counted. If every attempt is malformed there is no question to store and the provider's
  own error is raised.
- **The correction carries every defect raised so far**, not only the latest attempt's. Showing one
  attempt at a time let the model fix the current fault and reintroduce the previous one: observed
  as verbose options → unbalanced options → verbose options again, three calls ending where they
  started.
- **This is not repair.** ADR-031's reasoning stands: the application never guesses which subtopic
  the model meant. It states what was wrong and asks the model to classify again. The distinction
  matters — a repaired claim would be an invented tag, whereas a retried claim is still the
  generator's own.
- **Attempts are history on one row, not rows of their own.** `questions.generation_attempts_json`
  records each attempt's claim, violations, failed checks and outcome. Separate rows per attempt
  would fill the bank with drafts that every later query — selection, calibration, counts — would
  have to learn to exclude, and the adaptive engine has no use for a question that was never valid.
  `failed_checks` reuses `QuestionCheck` and rides in the existing column, so widening the retry
  needed no migration.
- **An unresolvable id is stored as `NULL` with the claim as evidence.** `questions.topic_id` and
  `question_subtopics.subtopic_id` are foreign keys, so a claim naming an id that does not exist
  cannot be stored as-is. What is storable is decided by existence, not by correctness: a cross-topic
  claim stores verbatim (both rows exist; only the relationship is wrong), an over-long list stores
  verbatim, and a non-existent id is dropped with the raw claim readable in `content_json`.
- **The review queue offers only questions that passed deterministic validation.** A rejected claim
  is not a matter of opinion — the check names the fault exactly — so there is no verdict for a
  professor to add, and professor attention is the scarcest resource in this system. The failed
  questions remain in the bank behind a status filter, which is where the generator's failure modes
  are meant to be read.
- **The judge still never sees them**, by ADR-024's existing rule rather than a new one: a report
  that did not pass yields `skipped_evaluation()`, so a claim-failed question spends no judge calls.
- **Sections commit individually.** An LLM transport error partway through a batch now keeps the
  questions generated before it, for the same reason the claim failure does.

**Consequences.**

- A pathological section can cost three generation calls instead of one. `generation-plan` prices the
  optimistic case; it is not a ceiling, and it does not claim to be.
- Widening the retry to deterministic checks was measured before it was adopted. Of six questions
  that had failed validation in the bank, five failed a deterministic check and had used a single
  generation call, because validation ran after the loop had returned; only the one claim failure
  had been retried. Feeding the failures back took hard `debugging` questions from 2/6 to 6/6
  passing, with the mechanism visible in the drafts: declared `stdout` cases fell from 14 to 1.
- `questions` gains `generation_attempts_json`, so an existing local database must be deleted and
  recreated — ADR-014's `verify_schema()` names the column and the remedy at startup.
- The `validation_failed` count becomes a real signal rather than always zero, and the question bank
  needs a status filter to stay readable. The count stays visible so the filter hides nothing
  silently.
- `claimed_taxonomy_accepted` is a new deterministic check, derived from the stored attempts. It is
  emitted only for questions that have recorded attempts, so every question stored before this
  decision validates exactly as it did. It exists because the pre-existing `approved_taxonomy_ids`
  check structurally cannot see two of the violations: a claim of too many subtopics, and a dropped
  non-existent subtopic id that leaves a valid-looking remainder.

---

## ADR-033 — Personalization is the per-type instruction, not a block appended to the prompt

**Status:** accepted. Supersedes ADR-025.

**Context.** ADR-025 personalized generation by *adding* to the prompt: the shipped one-line type
instruction stayed, and after it came a block of inferred preference statements plus five or six
retrieved review examples. Measured against alternatives, that design never won.

- Its preference rules were not actionable. Of eight learned from 31 reviews, four could not change
  any output — "Avoid poor wording in prompts", "Poor wording is frequently associated with
  incorrect difficulty assessments". The extractor's `MIN_SUPPORTING_REVIEWS = 2` forced every rule
  to generalise across two reviews, and the only thing nine different wording complaints share is
  that wording was bad.
- Duplicates accumulated. `merge_candidates` matched on exact text while the extractor reworded the
  same rule each refresh, so 17 stored preferences were really 8 distinct ones. Three pairs cited
  *identical* evidence. The five injected rules covered two concepts; deduplicated they covered five.
- A fixed, published item-writing checklist in the type slot beat the whole appended block on every
  objective measure, across 10 runs of 4 arms: correct-option-is-longest 0.37 → 0.17, mean option
  length 61 → 48. The learned preferences did not separate from the shipped instruction.
- Retrieved examples were not the problem either, but they were not the solution: an arm with them
  and an arm without were indistinguishable at n=8, and both lost to the checklist.

What did work was replacing the type instruction with one rewritten from the reviews *of that type*.
It captured requirements no generic source could know — "not book-specific", "not trivial recall" —
both traceable to specific review comments, and it produced the best-reviewed arm in a blind hand
review (3 approvals, 0 rejections of 6).

**Decision.**

- **The learned instruction occupies the type-specific slot.** `build_prompt` takes a
  `type_instruction` override; personalization replaces the shipped one-liner rather than arriving
  after the prompt. One row per `QuestionType` on `type_instructions`.
- **The shipped text is kept and the rules are appended to it.** It carries the format contract —
  which fields to fill, how the test harness runs — which is a fact about this application, not a
  preference anyone reviewed.
- **Rules accumulate and are edited; the instruction is never rewritten from scratch.** Measured over
  six rounds of a closed loop: a wholesale rewrite each round drifted from "test a single concept,
  not a collection of unrelated facts" to "avoid broad, unrelated content", and dropped specific
  rules about annotating defects and verifying a single correct option entirely. The rewriter is
  shown the rules it already has and returns them edited.
- **A type with no reviews learns nothing** and keeps the shipped instruction. Rules invented from
  no evidence are not personalization.
- **There is one generator.** With personalization in the type slot, `base` and
  `personalized-context` differ in nothing, so the split, the `generator` request field and the UI
  selector are removed. `GeneratorKind.PERSONALIZED` stays for rows already stamped with it.
- **Retrieval and preference statements are removed**, with them `app.personalization.retrieval`,
  `context`, `embeddings`, `learner`, `service`, `app.domain.preferences`, `preference_statements`,
  `review_embeddings`, and the preferences page and API.

**Consequences.**

- The whole `MAX_PREFS_IN_PROMPT` / `SOFT_PREF_FLOOR` / `merge_candidates` apparatus disappears: with
  one instruction per type there is nothing to rank, threshold or deduplicate.
- Personalization now needs feedback *per type*. Reviews spread across seven types learn more slowly
  than one global profile did — but a global profile that could not change an output was not
  learning at all.
- What the generator is told is now readable in one place, per type, on `/instructions`. The previous
  design could only be reconstructed by tracing which preferences cleared a confidence floor and
  which examples retrieval happened to return.
- Questions generated before this decision keep their `personalization_context`, and the question
  detail page still renders it. Deleting the display would drop evidence attached to real questions.

---

## ADR-034 — Calibration is reported as four cells per question type, and never blames an unaskable judge

**Status:** accepted

ADR-029 put breakdowns "by difficulty, question type, generator, rubric version" out of scope. That
was right while the question was *"can this judge be measured at all?"*. The question is now *"which
judge, for which question type, could be trusted to approve without me?"*, and a pooled two-valued
agreement figure cannot answer it. This decision reverses the question-type and rubric-version half
of that exclusion. Difficulty and generator breakdowns stay out of scope.

Three things are added to `app/calibration/`, all read-only and all derived from pairs that already
existed:

- **`QuadrantCell`** — the judge label crossed with the professor label, as four named values rather
  than `agrees: bool`.
- **`TypeCalibration`** — one `CalibrationReport` per `QuestionType`, over the same arithmetic.
- **`CalibrationPair.missed_metrics` / `.false_alarm_metrics`** — the same comparison
  `MetricAgreement` aggregates, kept per question so the output is a work list and not a rate.

**Why four cells rather than agreement:** the two agreeing cells are not interchangeable and neither
are the two disagreeing ones. `auto_accept_precision` is `confirmed_good / (confirmed_good +
missed)` — the two cells where the judge did not accept are *absent from it entirely*, because
auto-acceptance would never have released those questions. A professor reading one agreement figure
cannot see that, and so cannot tell a judge that is dangerous from one that is merely strict.

**Why per question type:** ADR-033 made the generation instruction per type. There are therefore
seven generators, and a figure pooled across them describes a mixture and authorises none of it.
The type is the unit a professor would ever switch on.

**Implications:**

- **`MISSED` is the only cell that blocks auto-acceptance.** `FALSE_ALARM` costs coverage and
  nothing else — the gate is advisory (ADR-031), so a strict judge delays no question today and
  loses none. The page says so, because a professor who treats the two as equally bad will spend
  their effort on the harmless one.
- **A fault is attributed to a named judge only where the professor's vocabulary can contradict it.**
  `GENERATABILITY` has no entry in `PROFESSOR_OBJECTIONS`, so it never appears in either list, and
  the response publishes `unattributable_metrics` rather than staying silent. A miss no judge can be
  blamed for is reported as unattributed; blaming the nearest judge would send the professor to
  repair a prompt that was not at fault.
- **A type with no measured pair is omitted, not reported as zeroes.** Seven empty rows would bury
  the one or two carrying evidence. Questions predating `question_type` group under `null`, last.
- **Pairs carry `rubric_version`, and a report names every version it drew on.** Repairing a judge
  prompt raises `RUBRIC_VERSION`, after which older pairs measure a judge that no longer runs.
  `build_calibration_pairs(rubric_version=...)` narrows to one; the default stays unfiltered so a
  figure the professor has already read does not silently change, and the mixture is disclosed
  instead.
- **Still no new table, no new column, and no write.** The four cells are a projection of pairs the
  previous report already built. Calibration remains an observation about history (ADR-029).
- **Still no automation.** This decision reports where to work. It does not approve a question, does
  not change a status, and does not turn anything on. Auto-acceptance, audit sampling and any
  revocation mechanism remain undecided and unbuilt.

---

## ADR-035 — One question in three is held back from judge repair

**Status:** accepted

ADR-034 turned calibration into work lists: the questions a named judge got wrong, so its prompt can
be rewritten. That creates a failure mode the report did not have while it was only a rate. If the
professor rewrites a judge prompt against *every* pair, re-runs the judges and reads the agreement
figure, the figure rises whether or not the judge improved — the prompt has been fitted to the
questions it is then scored on.

`app/calibration/` therefore splits the pairs. `is_held_out(question_id)` is
`question_id % HELD_OUT_DIVISOR == 0`, with `HELD_OUT_DIVISOR = 3`. Held-out pairs are excluded from
every repair list on the page and from `TypeCalibration.to_repair()`. They are the only pairs behind
`TypeCalibration.check_report`, which is what a repaired judge is scored on.

**Why keyed on the question id:** the split must not move. A random draw would re-draw itself on
every request, and a recency split would migrate: a judge repaired against one draw would be scored
on a set that had since absorbed the very questions it was tuned on. The id is assigned once and
never changes, so a question is in the same half before and after any repair.

**Why one in three rather than one in two:** the repair list is what the professor reads to find a
pattern, and a pattern is what justifies a prompt change. Halving that list costs more than the
check set gains.

**Implications:**

- **The split governs judge repair only.** `refresh_type_instruction` (ADR-033) is untouched: it
  learns the *generator's* instruction from reviews, and the generator is measured by the
  professor's approval rate, not by the judge. Applying one split to both would hold questions back
  from a learner that has no leakage problem.
- **`report` still covers every pair and is unchanged.** The check figure is published beside it,
  not instead of it. Narrowing the number the professor has already been reading would be a silent
  restatement of the thing they use to decide.
- **The split divides evidence, it does not create it.** Below roughly
  `MIN_INFORMATIVE_SAMPLE * HELD_OUT_DIVISOR` measured questions of one type, there is not enough
  for both a repair list and an honest score, and the page says so rather than printing a rate over
  four questions. This is a real limitation of doing this at current bank sizes, not a detail.
- **The rule is published, not implied.** `held_out_divisor` is in the API response and each pair
  carries `held_out`, so a client states the rule rather than inferring it from which ids happen to
  be flagged.
- **Nothing enforces the discipline.** A professor can open a held-out question from any other page.
  The split removes it from the list they work from and names why; it is not access control, and
  claiming otherwise would overstate what a read-only report can do.

---

## ADR-036 — A training run points at a frozen question set, and coverage is a property of the set

**Status:** accepted

Two things are added, both read-only except for one deliberate write.

**Coverage** (`app/coverage/`) reports a grid of **subtopic × difficulty** over approved questions,
with three states per cell: `EMPTY` (no question), `THIN` (fewer than `MIN_QUESTIONS_PER_CELL`) and
`READY`. **Question sets** (`question_set_versions`, `question_set_members`) freeze the approved
bank under a name, and are never edited afterwards.

**Why coverage is not derivable from the questions:** the adaptive engine selects a **subtopic**
first and a **difficulty** second (fixed adaptive decisions). A bank in which every question is
excellent is still unusable if one subtopic has no hard question, because that is a request the
engine can make and cannot satisfy. Quality is a property of a question; coverage is a property of
a set, and nothing in the review pipeline measures it.

**Why the grid is walked from the taxonomy:** grouping questions by subtopic produces a report in
which a subtopic nobody has written for simply does not appear — the one row the professor most
needs. So the report iterates the approved curriculum and looks each cell up, defaulting to zero.

**Why a cell needs three questions rather than one:** a served question drops to
`LOWEST_PRIORITY`, so the engine prefers a different question next time. With one question in a
cell there is no different question to prefer and the student meets it again immediately. Three is
the smallest number that avoids that; the professor may demand more.

**Implications:**

- **`EMPTY` and `THIN` are never merged.** `is_servable` is false only while a cell is empty —
  that is the blocking condition. `is_ready` additionally requires no thin cell. Collapsing them
  would make a bank needing one more question look like a bank needing a hundred.
- **Only `APPROVED` questions count.** A question that passed deterministic validation carries no
  professor verdict and must not reach a student.
- **A set is immutable.** There is no update method on `QuestionSetRepository` and no edit route.
  A snapshot that could change answers nothing about what a cohort was served. `question_count` is
  frozen at creation and published beside the live `member_count`, so a set that lost a row to a
  deleted question reads as damaged rather than as a set that was always smaller.
- **An empty set is refused.** Creating one would leave a named, dated, permanently useless row
  that later reads as a real snapshot of an empty moment.
- **The grid cannot be turned into a work queue automatically.** ADR-031 gives the *generator* the
  choice of topic and subtopics; the professor selects a chunk, a difficulty and a type. So a gap
  is filled by generating from a chunk that teaches that subtopic and then checking what the
  generator claimed. The page says this rather than offering a button that cannot exist. Adding a
  requested-subtopic field to the generation request would change ADR-031 and needs its own
  decision — deferred until the gap counts show it is worth it.
- **No training link is built.** `app/adaptive/` is still a boundary with no engine, so there is
  nothing to link to. The page lists that as deferred rather than rendering a link that would not
  work. *Superseded in fact by ADR-041:* the engine exists, and the set list now links to
  `/students#start`, where a run is begun against a chosen set. Nothing else in this entry changes.

---

## ADR-041 — The adaptive engine: partial-credit BKT, a floored weakness, and a per-student reuse filter

**Status:** accepted

The adaptive design fixes the mechanism — BKT per topic, weakness per subtopic,
weakness-weighted roulette, mastery-banded difficulty, priority-ordered
selection, 0-100 scores. It leaves four rules undefined that no engine can run
without. This entry decides them. Nothing here redesigns the fixed mechanism;
each item fills a hole inside it.

**1. A partial score is a partial observation.**

BKT updates on a binary observation, but a testable question scores `passed_tests / total_tests`.
The engine computes both posteriors — the one for a correct answer and the one for a wrong one —
blends them by `score / 100`, then applies the single learning transition:

```
posterior = f·P(L|correct) + (1 − f)·P(L|wrong)      where f = score / 100
p_known'  = posterior + (1 − posterior)·p_learn
```

**Why not binarize at a threshold:** 10/10 and 6/10 are different evidence about whether a student
knows a skill, and a threshold discards the difference. It also puts a cliff at the pass mark,
where one test case flips the update to its opposite. The blend is continuous, reduces exactly to
standard BKT at 0 and at 100, and needs no threshold constant that nobody can justify.

**Why blend before the transition:** the transition is affine in the posterior, so blending on
either side of it yields the same number. Before it reads as what it is — one blended observation,
followed by one opportunity to learn.

**2. Weakness moves by a fixed rate and never reaches zero.**

`weakness' = weakness + α·((1 − score/100) − weakness)`, with `α = 0.3`, clamped to
`[MIN_SUBTOPIC_WEAKNESS, INITIAL_SUBTOPIC_WEAKNESS]` = `[0.05, 1.0]`.

**Why a floor:** weakness *is* the roulette weight. A subtopic that reached zero would have zero
draw probability and could never be asked again — the exploration half of "exploitation of weak
areas while retaining exploration" would be gone precisely where mastery was demonstrated once and
may have decayed since. At 0.05 against nine untouched subtopics that cell is still drawn about one
time in 180: rare, not impossible.

**Why a moving average rather than a running counter:** it needs one stored float per
(student, subtopic) and weights recent evidence more heavily, which is what "current weakness"
should mean.

**3. A student is not re-served a question they have already answered while an unseen one remains.**

The fixed rule is kept exactly: a served question's priority drops to `LOWEST_PRIORITY`, and
`priority` and `times_used` remain properties of the question, global to the bank. The engine adds
one ordering key *above* them — within a cell, questions this student has not answered sort before
questions they have.

**Why:** the fixed rule was written for one learner. With two, student A answering a question
demotes it for student B, who has never seen it; and B could be handed the same question twice
while an unseen one sat in the same cell at lower priority. Ordering on the student's own history
first fixes both without touching the global column and without disabling reuse: once the cell's
unseen questions are exhausted, seen ones are offered again, which is the reuse the design asks
for.

**4. An empty cell relaxes difficulty before it redraws.**

Roulette can name a subtopic whose (subtopic, difficulty) cell holds no question. The engine tries,
in order: the same subtopic at the nearest other difficulty; then a fresh roulette draw excluding
the exhausted subtopic; then it raises. Every fallback is logged.

**Why difficulty first:** the subtopic is the measured weakness and the thing worth practising.
Difficulty is derived from a coarse three-band mapping and is the cheaper of the two to compromise.
From `medium` the engine steps to `easy` before `hard` — serving a struggling student something too
hard is the worse error.

**Why it is logged and not absorbed:** a bank with gaps will fall back constantly, and an engine
that silently serves the wrong difficulty still looks like an engine that is adapting. The coverage
grid (ADR-036) already names those gaps; the log is what ties one served question to one of them.

**Implications:**

- Per-student state rows are created on first touch, with `p_init` and
  `INITIAL_SUBTOPIC_WEAKNESS`, never seeded in bulk. A subtopic added to the curriculum after a
  student began is therefore ordinary rather than a special case.
- `MIN_SUBTOPIC_WEAKNESS` and the learning rate live in `app/adaptive/state.py`, not
  `app/domain/mastery.py`. The domain module owns the values both loops share and states that the
  updates themselves belong to this package.
- The roulette takes an injected `random.Random` and iterates its weights in sorted id order.
  Selection that depended on dict ordering could not be reproduced from a recorded seed, and the
  tests would be flaky.
- **Student-submitted code is executed by `LocalCodeRunner`, which is a bounded subprocess and not
  a sandbox.** It was built for model-generated code (ADR-023). Arbitrary submitted code is a
  larger threat, and this is acceptable only while the application runs locally for one professor.
  Exposing training to real students over a network requires a real sandbox first; that is a
  separate decision, not an implementation detail of this one.
- **`app/adaptive` depends on `app/validation`, and on nothing else new.** Scoring a submitted
  program means running it, and duplicating a runner would be worse than the dependency. Reading a
  question's stored test cases moved to `app.validation.runner.parse_test_cases` for this reason:
  the parser used to live in `type_checks.py` and would have dragged `app.generation.schemas` into
  the student loop. The engine therefore imports **no** part of `app.generation`, which
  `tests/test_boundaries.py` now enforces alongside the existing ban on `app.web` and the ADR-001
  separation from `app.personalization`.
- **A served question is recorded before it is answered, and re-asking returns it.** `serve_next`
  is idempotent while an attempt is open. Otherwise reloading the page would abandon the open
  attempt and let a student skip any question they disliked — a selection bias the mastery estimate
  cannot see, because the skipped question leaves no trace.
- **Parsons puzzles are scored on block order only.** The stored `indents` are not assessed:
  nothing collects indentation from a student yet, and marking against a field the answer cannot
  express would fail every submission. This becomes a partial score when the ordering UI grows
  indentation.
- **A malformed answer is a wrong answer, not an error.** Typing `banana` where an option index was
  expected scores zero. Only a question that cannot be marked at all — no options, no test cases —
  raises, because that is a defect in an approved question rather than in the answer.
- ADR-036 records that no training link is built because there was no engine to link to. When the
  engine ships the coverage page gains that link; nothing else in ADR-036 changes.

**A served question never carries its own answer.** `ServedQuestionOut` lists every presentable
field explicitly instead of publishing the stored `content`, which holds `correct_option_index`,
`correct_answer`, `expected_output`, `correct_order` and `reference_solution`. A whitelist per type
is the only shape in which adding a question format cannot leak its answer by default. Parsons
blocks are additionally shuffled, seeded on the attempt id — stored order *is* the correct order,
and a reload must not re-pose the puzzle differently.

**Implementation status:** complete and reachable. `app/adaptive/state.py`, `selection.py`,
`scoring.py` and `service.py` over the five student tables in `app/persistence/models.py`;
`app/web/routes/api/students.py` exposes the nine endpoints; `/students`, `/students/{id}` and
`/training/{id}` are the pages. `get_adaptive_engine(session)` returns the real
`AdaptiveTrainingEngine`; `NullAdaptiveEngine` is gone.

Not built, and not pretended to be: item analysis per frozen set, any notion of a cohort, and
indentation in Parsons answers.

One branch is defensive rather than reachable: because the roulette is weighted only over
subtopics the set can answer, and the difficulty fallback tries all three bands, "subtopic
exhausted at every difficulty" cannot occur through the empty-cell route. It survives as insurance
against the two queries drifting apart. What *is* reachable, and tested, is a question whose
subtopic tag outlived the subtopic: there is no topic behind it, so no difficulty can be derived
and the engine drops it.

## ADR-042 — The coverage page is read topic-first, and the button that would close a gap refuses

**Status:** accepted. Supersedes nothing; it changes how ADR-036's grid is *presented* and adds a
deliberately unimplemented endpoint beside it.

**Context.** ADR-036 gave the professor a flat subtopic × difficulty grid and a gap list. Both are
correct and neither is usable at curriculum scale: a taxonomy with sixty subtopics renders as a
hundred and eighty rows in taxonomy order, with the empty cells scattered through it. The
professor's question is not "what does the bank contain" but "what should I write next", and the
old page answered the first.

**Decisions.**

- **The topic is the unit the page is read in.** `CoverageReport.topics` groups the rows;
  `TopicCoverage` carries that topic's cell states, its distinct approved questions, its gap count
  and its shortfall. A topic is the right grouping because a *chunk teaches one topic* — a gap in
  another topic is not work the professor can act on in the same breath.
- **`subtopics` is derived from `topics`, not stored beside it.** Two lists of the same rows
  eventually disagree, and the one that disagreed would be whichever the professor happened to be
  reading. The flat list survives on the API because a client asking "which subtopics are short"
  should not have to walk a tree.
- **Cells that are already ready are hidden by default.** They are not work. They stay one
  checkbox away, because a professor checking whether a subtopic they remember writing for is
  actually covered is a real question the page must still answer.
- **Gaps are counted in gaps, and questions are hedged.** A topic reports "5 gaps · up to 12
  questions". The shortfall sum is an *upper* bound, not a minimum: a question may claim three
  subtopics (ADR-031), so one generation can close a cell in three rows at once. Reporting "12
  questions needed" would overstate the work by up to three times, and reporting a computed minimum
  would understate it, because whether one question can serve three subtopics depends on what the
  generator writes.
- **Per-topic question counts come off `QuestionRow.topic_id`, never from a join through the
  subtopics.** A question claims exactly one topic but up to three of its subtopics, so joining
  would multiply it and report a topic as holding more questions than exist.
- **The target is a setting, not a constant.** `MIN_QUESTIONS_PER_CELL` is the default of
  `build_coverage_report(minimum_per_cell=...)`, and every fraction the page prints is derived from
  the value in force and shown next to it. Baking `3` into the copy would make the page lie the
  first time anyone raises it.

**The refusing endpoint.** `POST /api/coverage/generation-runs` accepts the selected targets and
raises `FeatureNotAvailableError` (501). This is deliberate, and it is the honest shape:

- Selecting gaps is real work the professor can do, and the selection is meaningful data.
- Acting on it is not built and cannot be faked. The generator chooses its own topic and subtopics
  from the chunk it is given (ADR-031); it cannot be aimed at "while loops · hard". Closing that
  gap means finding a chunk that teaches while loops, generating from it, and reading back what the
  generator claimed — and **nothing ranks chunks by the subtopic they teach**. That retrieval step
  is the missing piece, not the button.
- The alternative was to omit the control entirely. Rejected: the page would then show the
  professor exactly what is missing and no way to say so, and the missing capability would be
  invisible instead of named. The endpoint states which step does not exist,
  which is what an honest placeholder should do.

**Implementation status:** the grouping, the per-topic counts, the gap selection and the refusal are
complete and tested (`tests/test_coverage.py`). Chunk ranking by subtopic is not started. Until it
exists, a professor closes a gap by generating from a chunk on the questions page and checking the
claim afterwards, exactly as before — the coverage page now tells them which chunk to look for.

## ADR-043 — The professor console is a Next.js client of the JSON API, beside the Jinja UI

**Status:** accepted. Supersedes nothing: the server-rendered Jinja UI keeps
working and keeps its routes.

**Context.** ADR-027 already settled that `routes/api/` is the single implementation of every
professor capability and that `routes/pages.py` is *one of its clients*. The API is complete in that
sense — 52 endpoints, 138 Pydantic response models, and no capability reachable only through a
template. That leaves the presentation layer genuinely swappable, which is what makes a second
client cheap rather than a fork.

The Jinja UI is at its limit for three screens in particular. The coverage grid, the review queue
and the judge batch runs all want interaction the server-rendered page cannot give without
reloading: a filter that does not lose scroll position, a poll that updates one region, an editor
beside a diff. Two spikes in `spikes/` were attempts to get there with more CSS.

**Decisions.**

- **The frontend is a client of the JSON API and nothing else.** It holds no business rule, no
  scoring, no taxonomy validation, no gate arithmetic. Anything it needs that the API does not
  expose is added to `routes/api/` first, exactly as a page would be. This keeps ADR-027's
  direction intact with a second client attached.
- **Its types are compiled from the backend's own OpenAPI document**, not written by hand
  (`frontend/scripts/generate-api-types.mjs` → `src/lib/api/schema.d.ts`). A hand-written interface
  is a second declaration of a shape Pydantic already owns, and it drifts silently. Compiling it
  means a renamed field is a failed build, not a blank column. The compiled file is committed so a
  build needs no Python; the dump is not.
- **The browser talks to `/api/*` on its own origin** and Next forwards it to FastAPI. CORS is a
  deployment concern, not a development one, and the backend origin never enters the client bundle.
  `CORS_ALLOW_ORIGINS` stays for the case where the two are deployed apart.
- **The error envelope is the contract.** `app/errors.py` answers JSON only when the request asked
  for it, so the client always sends `Accept: application/json`, and it surfaces the backend's own
  `code`, `message` and `detail` rather than a generic failure string. The API states *why* it
  refused — an invalid document, a question with no verdict, an unreachable provider — and that
  sentence is the useful one.
- **Both UIs stay.** The Jinja templates are not deleted, not frozen and not reimplemented ahead of
  need. A section moves when its Next.js screen is actually built; until then
  the console links to the section and says the screen does not exist yet. A
  stub that renders an empty table would read as "there is nothing here",
  which would be a misleading placeholder.

**Alternatives rejected.** Replacing the Jinja UI wholesale: it works, it is tested, and a rewrite
would trade working screens for unwritten ones with no capability gained. Adding client-side
JavaScript to the existing templates: it reintroduces a build step anyway, without types over the
API. A separate repository: the type generation reads the FastAPI app in-process, so keeping them
together is what makes `pnpm run api:types` a single command.

**Implementation status.** Shell, navigation, typed client, query layer, dashboard and the questions
list and detail screens are built and verified against a running backend. The other seven sections
are stubs that name their endpoints. `pnpm run check` (types, lint, tests) and `pnpm run build`
pass; the backend suite is unchanged by this work.

---

## ADR-044 — A generation run carries a spec per chunk, and the API compiles it

**Status:** accepted. Extends ADR-031's generation request; does not replace it.
`POST /api/questions/generate` keeps working exactly as it did.

**Context.** ADR-031 settled what a generation request names: a chunk, a difficulty and a question
type. One run therefore carries one difficulty and one format for every section in it, and produces
exactly one question per section. That is the right unit for "generate a question from this
section", and the wrong unit for the thing a professor actually does before a course starts — fill
a chapter.

Filling a chapter is not one instruction. A six-page section on loops can carry two hard coding
questions; the two-paragraph definition three sections later cannot carry one. Expressed through
the existing endpoint, that is one HTTP request per (difficulty, format) pair, with the arithmetic
of which chunk gets what reassembled in whichever client is driving — which is precisely the
duplication ADR-027 exists to prevent.

**Decisions.**

- **The unit of a batch request is the chunk, not the run.** `ChunkGenerationSpec` carries a section
  id, a count for each of easy / medium / hard, and the formats those questions may be drawn from.
  A run is a list of them.
- **Counts say how many questions; formats say what they may be.** Choosing three formats does not
  triple the count. Two medium questions with three formats chosen is two questions, and the
  compiler hands the formats out round-robin — with the cursor running across the whole chunk rather
  than resetting per difficulty, so one easy and one medium question with two formats get one each.
- **The compiler lives in the API** (`app/generation/batch.py`), is pure, and is exposed twice: once
  as `POST /api/questions/batch-plan`, which prices a sheet and makes no model call, and once inside
  `POST /api/questions/generate-batch`, which runs it. A client shows the totals the API computed
  rather than computing a second opinion. This is ADR-027's rule applied to a request shape rather
  than to a page.
- **Difficulties are walked in a fixed order** (easy, then medium, then hard) so that a plan is
  reproducible and a professor can predict which question is generated first.
- **A repeat is counted, not refused.** Asking a chunk for three medium coding questions is three
  identical requests today: `QuestionSpec.seed` is carried on the spec but never reaches the prompt,
  so nothing makes the second differ from the first. `identical_repeats` reports how many planned
  questions repeat a (chunk, difficulty, format) already planned, and the console says so before the
  run. Refusing it would be the application overriding a professor's judgement about their own
  material; hiding it would be letting them buy duplicates by accident.
- **A chunk that asks for questions must name a format**, and a sheet where every chunk asks for
  nothing is refused. Both are stated as errors rather than silently producing an empty run.
- **The batch shares one run id** and keeps every other property of a run unchanged: one generation
  call plus one judge call per metric per question, each question committed on its own, so a
  provider failure part-way through keeps what has already been paid for (ADR-032).

**Known limitation.** The run is synchronous. A sheet asking for thirty questions is thirty
generation calls — up to ninety if defects are retried — plus one judge call per metric per
question, made in sequence inside one HTTP request. There is no run record, no worker and no
progress endpoint; the console warns before a long run and reports what was actually created
afterwards. Making a batch outlive its request is the obvious next step, and the judge batch
service (ADR-030) is the shape to copy.

**Alternatives rejected.** Letting the client fire one `/generate` call per (difficulty, format)
group: it puts the compiler in the browser, so the Jinja UI and the console would each need their
own copy and could disagree about what a sheet costs. Adding a `count` to the existing request: it
would make one difficulty and one format apply to every section in the run, which is the constraint
this ADR exists to remove. Refusing repeats outright: see above.


---

## ADR-045 — A book can be managed after import, and the document that makes one is served

**Status:** accepted. Extends ADR-012 to ADR-016; changes none of them. Structure is still declared
by the document and never extracted by the application.

**Context.** Import was the only thing that could happen to a book. A title typed wrong at upload
stayed wrong, a book imported by mistake stayed forever, and the shape of a valid document was
described in prose inside `books.html` — hand-written, and free to drift from
`app/ingestion/schema.py` without anything failing. Meanwhile the professor console had no books
screen at all.

The producing problem is real: a professor has a PDF and needs structured JSON, and this repository
will not convert one (ADR-016). What it can do is state the contract precisely enough that an
assistant can satisfy it.

**Decisions.**

- **The instruction that produces a document is generated from the contract**
  (`app/ingestion/authoring.py`), never typed into a template. The schema version, the accepted
  extensions and all three closed vocabularies are read from the schema and the enums; a vocabulary
  value with no professor-facing meaning fails at import, and `tests/test_ingestion_authoring.py`
  fails if the prompt stops naming every value. The worked example inside the prompt is parsed by
  the real validator in the same test, so the example cannot become one the application would
  refuse.
- **The prompt is advisory and says so.** It grants nothing. Whatever comes back is validated in
  full by `parse_book_document`, which is why the console can offer it without weakening ADR-013's
  "rejected in full, before any row is written".
- **It is served, not duplicated.** `GET /api/books/document-guide` returns the prompt, the example
  and the vocabularies, and both UIs render that one payload (ADR-027).
- **Only labels are editable** (`PATCH /api/books/{id}`: title, author, notes). Chapters, sections
  and section text come from the document, so a wrong boundary is corrected by fixing the document
  and importing it again. A blank title is refused — a book must stay identifiable in a list —
  while a blank author or note clears the field, because "no author is printed" is a correction.
- **Deleting refuses by default while questions cite the book.** A question records its grounding
  inside a frozen `QuestionSpec` rather than as a foreign key (ADR-036), so deletion cannot cascade
  to it and nothing repairs the citation. `DELETE /api/books/{id}` raises `ResourceInUseError` (409)
  naming the count; `force=true` is the professor overruling that with the number in front of them,
  and the response reports how many citations were stranded. The questions themselves are kept.
- **Deleting removes the retained upload.** The document is retained to make an import reproducible;
  once the import is gone, the file is an orphan nothing can be traced back to. A file already
  missing does not block the delete.
- **A pasted document is a first-class input.** A reply from an assistant is text before it is a
  file, so the console turns pasted JSON into the same multipart upload under `pasted-book.json`.
  The browser checks only what needs no knowledge of the contract — does this parse, is it under the
  size limit — because a second copy of the schema in the client is a copy that can disagree.

**Alternatives rejected.** Writing the prompt into the console: it would drift from the schema
silently, and the Jinja UI would need its own copy. Adding a re-import-over-this-book endpoint: the
import path already produces a new book from a corrected document, and replacing rows underneath a
book id would change what a question's citation refers to without saying so. Deleting silently and
reporting afterwards: the count is only useful before the decision. Validating the document in the
browser to fail faster: the schema has one implementation, and it is the backend's.

---

## ADR-046 — A curriculum version can be managed after upload, and the document that makes one is served

**Status:** accepted. Extends ADR-021; changes none of it. Structure is still declared by the
uploaded document and never edited row by row. The mirror of ADR-045 for taxonomy, with one
deliberate divergence: deletion.

**Context.** Upload was the only thing that could happen to a curriculum version. A label typed
wrong in the document stayed wrong; a subtopic name a professor wanted reworded could only be
changed by uploading a new document, which creates a new version with new row ids and therefore
detaches every question's `topic_id` and every student's measured weakness — the exact loss stable
ids exist to prevent. A version uploaded by mistake stayed forever. And the shape of a valid
taxonomy document was described in prose inside `curriculum.html` ("Required keys: schema_version,
label, topics, and each topic's subtopics") and in a file under `docs/` that nothing imported and
nothing served — both free to drift from `app/curriculum/taxonomy_schema.py` without anything
failing.

Meanwhile the version page has told professors, since ADR-021, that a stable identifier "survives
display-name edits" — a promise nothing in the product let them exercise.

**Decisions.**

- **The instruction that produces a taxonomy document is generated from the contract**
  (`app/curriculum/authoring.py`), never typed into a template. A taxonomy document has no closed
  vocabularies, so what books renders as three enum lists this renders as a **field reference read
  out of the Pydantic field metadata**: every path, whether it is required, and both bounds. A field
  added to `TaxonomyDocument`, `TaxonomyTopic` or `TaxonomySubtopic` without a professor-facing
  meaning raises at import, exactly as an undescribed enum value does for books. The two rules a
  producer cannot infer are stated explicitly: names are compared through `normalize_label`, so two
  spellings of one name are a rejection, and `extra="forbid"` means one invented key rejects the
  whole document.
- **The worked example lives in the module, not in `docs/`.** `EXAMPLE_DOCUMENT` interpolates
  `SCHEMA_VERSION`, so a schema bump cannot leave the served example claiming the old version, and
  serving the guide never depends on a repository path or the process working directory.
  `docs/taxonomy_document_example.json` is kept and pinned: a test asserts it equals the served
  example, and the real `parse_taxonomy_document` parses that example, so neither can rot.
- **It is served, not duplicated.** `GET /api/curriculum/document-guide` returns the prompt, the
  example and the field reference, and both UIs render that one payload (ADR-027). The field
  reference is published structurally as well as inside the prompt, so a form can bind its input
  limits to the contract instead of hard-coding 300.
- **Only display names are editable**, each on its own path: `PATCH /api/curriculum/versions/{id}`
  for the label, `PATCH /api/curriculum/topics/{id}` and `PATCH /api/curriculum/subtopics/{id}` for
  a name and a description. Separate paths rather than a nested payload under the version: a payload
  carrying `topics: [...]` would have to decide whether an absent entry means unchanged or deleted,
  which makes a structural edit *expressible* and merely refused. One path per row, with
  `extra="forbid"` on a two-field model, makes it inexpressible — a stronger guarantee than a
  validation rule. A blank label or name is refused, because a version must stay identifiable in a
  list and a subtopic's name is what the generator and the four judges are shown; a blank
  description clears the field, because import already stores an empty description as null.
- **A rename changes the name and nothing else.** `stable_id` is assigned at upload from the name as
  it then stood (`app/curriculum/taxonomy_ids.py`) and is never recomputed, which is what keeps a
  student's measured weakness and a question's tagging attached to the same row. The consequence is
  that after a rename the id no longer equals a hash of the current name, and **that is correct**:
  the id is an identity, not a checksum. It records the name the concept was imported under.
  Recomputing it would detach every measurement taken under the old id and contradict ADR-021.
  Nothing in the codebase recomputes an id from a stored row, so the divergence is unobservable to
  every code path — a test asserts it deliberately, rather than leaving it to be found and "fixed".
- **A rename re-applies the document's duplicate-name rule.** This is the one check renaming a book
  did not need. The upload validator refuses two topics whose normalised names collide, and a rename
  can reintroduce that collision with the validator out of the path, so the service compares
  siblings through the same `normalize_label` and names the sibling it collides with. Topic names
  are unique within a version, subtopic names within a topic; the same name in another version is
  fine, because versions are independent snapshots.
- **Deleting refuses by default, and two cases are refused outright.** A curriculum version is named
  in more ways than a book is: `questions.curriculum_version_id` and `questions.topic_id`,
  `question_subtopics` rows, frozen question sets, and `student_topic_mastery` and
  `student_subtopic_weakness`. **None of the declared `ondelete` clauses fire** — the engine sets no
  `PRAGMA foreign_keys` (`app/persistence/database.py`) and SQLite defaults it off, so what actually
  cleans up is the ORM's own `cascade="all, delete-orphan"`: version, topics, subtopics, evidence,
  and nothing else. Everything else is left holding an integer that names a row which no longer
  exists. `DELETE /api/curriculum/versions/{id}` therefore raises `ResourceInUseError` (409) naming
  every count, and `force=true` is the professor overruling that with the numbers in front of them.
- **`force` does not override a frozen question set, and does not override the approved version.**
  A set is immutable by decision (ADR-036) and no endpoint or repository method can delete one, so a
  set whose taxonomy is gone is a permanently failing coverage report with no remedy at all — there
  is no professor judgement for a flag to express. And the version `GET /curriculum/approved`
  returns is what generation grounds itself in; deleting it would either stop generation or, worse,
  silently fall through to the previously approved version and re-ground the product on a different
  taxonomy with nobody deciding to. The remedy there is one step and always available: upload a
  replacement, which becomes approved immediately (ADR-021), after which the old version deletes.
  Which taxonomy the product is grounded in then only ever changes by an upload, which is what
  ADR-021 says.
- **Deleting strands rather than repairs, and reports by count first.** The delete does not clear
  `question_subtopics`, `student_topic_mastery` or `student_subtopic_weakness`. Clearing them would
  be the delete doing more than was asked and destroying measurement without naming it. For the same
  reason this decision does **not** enable `PRAGMA foreign_keys`: doing so would make the declared
  CASCADE on `student_subtopic_weakness` fire and *destroy* measured weakness rather than strand it.
  That is a whole-application behaviour change and needs its own entry.
- **Nothing on disk is removed, because nothing was kept.** A book's retained document is deleted
  with the book (ADR-045); a taxonomy upload retains no file, so `CurriculumLibraryService` takes no
  `Settings` and has no counterpart to `_delete_retained_document`. The guide says so, so a client
  does not offer a download of a file that was never stored.
- **A versions table can show its size without a query per row.** `CurriculumVersionSummary` gains
  `topic_count`, free because every caller already eager-loads topics, and `subtopic_count`, fed by
  one grouped query for the whole page. It is a required keyword rather than a defaulted one: a
  default of zero would render a populated version as empty. `CurriculumVersionDetail` keeps its own
  top-level counts even though the nested summary now repeats them — clients already depend on them,
  and this change is additive. The detail also carries `usage`, because the cost of a delete is only
  useful before the decision (ADR-045).

**Alternatives rejected.** *Serving `docs/taxonomy_document_example.json` as the example:* it cannot
interpolate `SCHEMA_VERSION`, it puts filesystem IO and a working-directory dependency on a route,
and it would make `app/` depend on `docs/`. *A nested `PATCH /versions/{id}` carrying the whole
tree:* it makes a structural edit expressible and reduces the guarantee to a validation rule.
*Recomputing `stable_id` on a rename so the id matches its name:* it would detach measured weakness
and contradict ADR-021; the id is an identity, not a checksum. *A second implementation of the
duplicate-name comparison:* the rule has one implementation, `normalize_label`, and the rename calls
it. *Letting `force=true` delete a version a question set was frozen against:* the set cannot be
edited or deleted and its coverage cannot be recomputed, so nothing is left for a professor to
decide. *Letting `force=true` delete the approved version:* the dangerous outcome is not the
failure, it is the silent fall-through to a different approved taxonomy, which a warning does not
prevent. *Cleaning up the dangling rows during the delete:* it destroys measurement the request
never mentioned; stranding, counted and reported first, is ADR-045's precedent. *Enabling SQLite
foreign-key enforcement so the declared cascades fire:* it would delete student weakness instead of
stranding it, and it changes every delete in the application. *A `label` override on
`POST /curriculum/versions`, mirroring `POST /books`:* a book's title is the printed title of a real
artifact a professor may need to disambiguate at upload, whereas a taxonomy's label is a name they
invented in the document they are uploading — so a wrong label is a wrong document, and with `PATCH`
in place the override buys nothing a rename cannot do one request later while adding a second source
for one field.

---

## ADR-047 — The roulette pool is scoped to one curriculum topic at a time

**Status:** accepted. Narrows the roulette-pool half of ADR-041; changes none of its other rules
(partial-credit BKT, the weakness floor, priority/reuse ordering within a cell, the difficulty
fallback order all stand as written).

**Context.** ADR-041 pools every servable subtopic across every topic in the question set and draws
one weakness-weighted roulette over the whole pool. `TopicRow.position` is stored and used to order
topics for display (the curriculum tree, coverage reports) but has never constrained what the engine
serves: a student's very first question could come from any topic, and a struggling student could be
served topic 3, then topic 1, then topic 3 again, in any order. The product decision is that BKT
mastery should progress through the curriculum topic by topic: a topic's subtopics only enter the
roulette once every topic before it (in position order) is done, and the roulette and priority pick
inside that topic are unchanged.

**Decisions.**

- **A topic is done at its own `TOPIC_ADVANCE_CEILING`, a threshold separate from difficulty
  banding.** The first pass reused `MEDIUM_MASTERY_CEILING` (0.85) — the same threshold that maps to
  `Difficulty.HARD` — to retire a topic, on the theory that the mastery band the engine already
  computes was one fewer constant to carry. Re-running `tune_adaptive_params.py` against a simulator
  extended to model sequential progression showed that was wrong: with a fixed question budget,
  retiring a topic at 0.85 leaves too few questions to reach later topics, and the search
  consistently preferred a materially lower topic-advance threshold (~0.60) than the difficulty-band
  boundary it had been sharing. `TOPIC_ADVANCE_CEILING = 0.60` (`app/domain/mastery.py`) is now its
  own constant; `MEDIUM_MASTERY_CEILING` stays at 0.85, unchanged, for difficulty banding. One
  consequence of the two thresholds not lining up: a `HARD` question is rarely requested directly any
  more, since a topic typically advances (0.60) before its mastery would reach the HIGH band (0.85);
  `HARD` mostly surfaces through the ADR-041 difficulty fallback (an `EASY`/`MEDIUM` cell that is
  empty) instead of as a topic's own requested difficulty.
- **Revisiting is strict, not cumulative.** Once a topic is retired for a student, its subtopics never
  re-enter that student's roulette pool, even if a later answer would have raised its weakness. The
  pool is always exactly one topic's servable subtopics, not "every topic unlocked so far."
- **An empty topic is skipped, not raised on.** If the current topic has no servable subtopic (a bank
  gap under it specifically), the engine advances to the next topic in position order rather than
  stalling the session. A gap early in the curriculum must not block a student who is otherwise ready
  to move on.
- **A gap the walk cannot get past is still reported as a gap.** If skipping empty topics runs out of
  curriculum without ever finding a servable topic, and at least one topic was skipped for being empty
  rather than for being mastered, the engine raises `NoQuestionAvailableError` — the existing
  bank-gap error, unchanged in meaning. Only when *every* skip along the way was a mastery skip does
  the engine treat the walk running out as genuine completion.
- **Finishing every topic ends the session.** When every topic is at or past
  `TOPIC_ADVANCE_CEILING`, the engine calls `TrainingSessionRepository.end` and raises the new
  `CurriculumCompletedError` (409,
  `curriculum_completed`) rather than falling back to ADR-041's whole-set pooling. A finished
  curriculum is a state to render on the student's screen, not a bank problem to fix — distinct from
  `NoQuestionAvailableError` for exactly that reason, even though both currently render the same way
  client-side.
- **A set with no curriculum link keeps the old pooled behavior.** `QuestionSetVersionRow
  .curriculum_version_id` is nullable (`ON DELETE SET NULL`, ADR-046) — a set can lose its curriculum
  after the version it was frozen against is deleted. With nothing left to sequence against, the
  engine falls back to pooling every servable subtopic, exactly as ADR-041 describes. Sequential
  progression is additive to sets that carry a curriculum link, not a replacement for sets that don't.
- **The walk is a plain position-ordered query, not the eager `CurriculumVersion` tree.**
  `CurriculumRepository.topics_with_subtopics_in_order` returns `(topic_id, [subtopic_id, ...])` pairs
  ordered by `TopicRow.position` then `SubtopicRow.position`, mirroring the existing light lookups
  (`topic_ids_for`, `topic_ids_in`) rather than hydrating `get_with_tree`'s full pydantic tree for
  what the engine needs once per draw.

**Alternatives rejected.** *Cumulative pooling (current topic plus every topic already advanced
past):* it reads as review mode, which is a real feature but a different one than "progress through
the curriculum sequentially" as asked; strict pooling is the literal request and the simpler
mechanism. *Sharing `MEDIUM_MASTERY_CEILING` between difficulty banding and topic advancement:* the
initial approach, on the theory that one fewer constant was simpler and that the mastery band the
engine already computes was reason enough to reuse it. The re-tuned simulator showed the two wanted
different values, so keeping them shared would have forced session length and difficulty banding to
fight over one number for no reason that survived contact with actual tuning data. *Treating any
exhausted walk as curriculum completion, including one that ran into a bank gap:* would silently
misreport a professor's unwritten questions as a student's finished curriculum — the opposite of
ADR-041's "surfaced rather than hidden" treatment of bank gaps.

---

## ADR-048 — PDF import is supported via automated structural inference

**Status:** accepted (narrows ADR-015 and ADR-016; ADR-012's original reasoning about heuristic risk
is unchanged, not disputed)

A `.pdf` upload is now accepted, alongside structured book JSON. `app/ingestion/pdf/` turns the PDF
into the same declared-document shape `app/ingestion/schema.py` already validates, via PyMuPDF
(`pymupdf`) and `pymupdf4llm`:

- When the PDF's own outline (`get_toc()`) is present, chapters and sections, and their page ranges,
  are read directly from it and marked `structure_source: "pdf_outline"` (HIGH confidence, per the
  existing `CONFIDENCE_BY_SOURCE` mapping — no schema or enum change was needed for this).
- When no outline exists, a narrow regex-only fallback looks for `Chapter N` / `N.N Heading`-shaped
  lines; if that finds nothing either, the book is split into arbitrary fixed-size page blocks purely
  so there is something to select. Either way, every unit produced here is unconditionally
  `structure_source: "producer_inferred"` (LOW), with a document-level `defect` warning, which makes
  the book `PARTIAL` via the existing `BookDocument.is_partial()`.
- Section text comes from `pymupdf4llm.to_markdown()` per page range, lightly cleaned (excess blank
  lines collapsed) but not reflowed, summarized or corrected.

**Why:** ADR-015's objection to heuristic extraction was that rules tuned on one textbook silently
mis-segment the next, with a failure invisible because the output still looks like a real structure.
A PDF's own embedded outline is not this application guessing — it is the publisher's own table of
contents, exactly the kind of declared structure ADR-015 asked for, just arriving as a PDF instead of
hand-typed JSON. That argument does not extend to the fallback tier, so the fallback is never treated
as though it were declared: it is unconditionally low-confidence and visibly partial, never presented
as a clean import. The professor's own stated need — selecting chapters/subchapters, with a later LLM
generating questions from whatever text comes out — does not require pristine extraction, only a
plausible boundary and readable-enough text, which is the bar this ADR holds to instead of ADR-016's
"no conversion code at all."

**Implications:**

- `app/ingestion/pdf/` is the only place in `app/` allowed to import `pymupdf`/`pymupdf4llm`;
  `tests/test_boundaries.py` enforces this by excluding that package from its grep-ban and by
  asserting no other PDF library (`pypdf`, `pdfplumber`, `pdfminer`) is installed or declared.
- `pymupdf`/`pymupdf4llm` are real, declared dependencies of `pyproject.toml` now, not merely
  installed. `pymupdf` is AGPL-3.0 (or commercially licensed) — a deliberate, recorded tradeoff for a
  library that is not redistributed, only run as part of this application.
- `SourceFormat.BOOK_PDF` is a new enum value; `app.ingestion.storage.FORMAT_BY_EXTENSION` and
  `_RAW_BOOK_EXTENSIONS` route `.pdf` to extraction instead of rejecting it. EPUB, Markdown, plain
  text and HTML remain rejected exactly as before — this ADR is scoped to PDF only.
  `app.ingestion.schema.parse_book_document`'s tail (version check, `BookDocument.model_validate`,
  error wrapping) is now `validate_payload`, shared by the JSON-transport path and the PDF path, so
  there remains exactly one place that decides whether a document is accepted.
- The chapter/section selection UI (`/questions/generate`, the book structure viewer) needed no
  changes: both already read persisted `Book`/`BookChapter`/`BookSection` rows, which carry the same
  `structure_source`/`structure_confidence`/warnings fields regardless of which producer wrote them.
- The original uploaded PDF is retained exactly like a retained JSON document today (ADR-013), so a
  correction is re-running extraction against the same source, not asking the professor to re-upload.

---

## ADR-049 — A taxonomy can be built by hand, as another producer of the same document

**Status:** accepted. Extends ADR-021 and ADR-046; changes none of either. Structure is still declared
by a whole document and never edited row by row.

**Context.** The only way to create a taxonomy was to upload a finished JSON document, so a professor
without one had to write it out or have an assistant write it, then paste it in. ADR-046 rejected
row-level structural edits on an existing version, because a payload or endpoint that can add, move or
delete one topic makes a structural edit *expressible* and detaches every question and measurement
from the ids they were recorded against.

**Decisions.**

- **The table is the page; the builder is a big modal opened from it.** The curriculum page shows the
  saved taxonomies as a table (with the active taxonomy above it) and nothing editable. Choosing a row,
  or its Preview button, opens a modal that takes most of the screen and holds the builder: the name
  as its title, an outline with search on the left, the selected topic and its subtopics on the right,
  and a bar of actions. **New taxonomy** opens the same modal blank. Importing a document the
  professor already has is an **Import** button at the top right of the page header, which opens a
  smaller modal holding the upload / paste form and the prompt, example and field reference. A
  successful save or import closes its modal; a refused one leaves it open with the work intact.
- **Choosing a saved taxonomy opens it in the builder, under its own name.** Two ways to save follow
  (ADR-050 added the first): **Save changes** edits that taxonomy in place, and **Save as new
  version** posts the draft as a new version and leaves the one that was opened untouched (a name left
  as it was gets " (copy)" so the two can be told apart in the list). Only the second is an upload, so
  only it asks before replacing the active taxonomy; the first keeps the version's status and rows,
  and what it removes is hidden, not deleted.
- **Unsaved work is never lost silently, and previewing is never blocked by it.** Closing the modal
  with changes asks first. Work left unsaved by a reload is kept in the browser, one slot per
  taxonomy (a new one, or a copy of a particular saved one), and offered back on the page (Continue
  editing / Discard). Opening or previewing a row, or starting a new taxonomy, never asks and never
  touches what is kept; only editing that same taxonomy again overwrites its own slot. An earlier
  version kept a single slot and asked "replace your unsaved taxonomy?" before opening anything else,
  which made looking at a saved taxonomy depend on settling unrelated work; per-taxonomy slots remove
  the conflict instead of asking about it. An unchanged copy is not kept: it holds nothing the saved
  version does not.
- **The builder produces the document and nothing else.** `frontend/src/app/curriculum/builder/` edits a
  draft in the browser, serialises it with `toTaxonomyDocument`, and sends it through the existing
  `POST /api/curriculum/versions` (`useImportTaxonomy`). The upload path adds no endpoint, model or
  migration, so everything ADR-021 guarantees still holds for it: the whole document is validated, an invalid one writes
  nothing, and a valid one becomes the approved version at once.
- **A new taxonomy is an upload; a saved one can also be edited.** Saving a draft typed from nothing,
  or "Save as new version", is an upload. "Save changes" on a saved taxonomy is the in-place edit of
  ADR-050 (`PUT /api/curriculum/versions/{id}/tree`), which is the one endpoint this PR adds.
- **The browser checks only that the draft is finished.** A blank label or name, no topics, or a topic
  with no subtopics is refused locally, and the message points at the row. Every other rule is the
  backend's, duplicate names included (`normalize_label` has one implementation), and its refusal is
  shown as it words it, with the draft left as typed.
- **Input limits are read from the served guide, not typed.** `limitsFromGuide` binds `maxLength` to
  the field reference `GET /api/curriculum/document-guide` publishes (ADR-046). Until the guide has
  loaded the inputs are unbounded rather than carrying a second copy of a number the backend owns.
  The schema version sent is likewise the guide's.
- **The draft is kept in this browser.** It is autosaved to `localStorage` (guarded: storage may be
  blocked or full) and offered back on the next visit, so a reload or a refused save loses nothing. It
  is dropped only after a successful save. It is a per-browser convenience, never a record, and the
  undo history is deliberately not stored.
- **Removal is immediate and undoable, not confirmed.** A confirm on every ✕ teaches people to click
  through it. Each removal can be undone from a toast (held while hovered), from a header Undo that
  keeps the last 20 removals, and with Ctrl+Z.
- **A save that would replace the live taxonomy says so first.** Because a valid save is approved
  immediately (ADR-021), the builder names the version it will replace before sending, and that
  questions and measurements already recorded stay with the older version.

**Known limits, recorded rather than hidden.**

- A version made in the builder is stored with `generated_by = "taxonomy-upload"`, so it is not
  distinguishable from an uploaded one in the list.
- A refusal reaches the browser as one string of `path: message` problems, joined by `; `
  (`topics.1.subtopics.1.name: Value error, duplicate subtopic name 'x'`). `taxonomy-refusal.ts`
  rewrites *how each problem is described* (positions counted from one, the topic or subtopic named,
  the parser's vocabulary dropped) and passes anything it does not recognise through unchanged, so
  it can never hide or invent a problem. It does not pin a problem to its row in the editor.
  That parse is a contract with the backend's wording, so `tests/test_taxonomy_builder_contract.py`
  pins the real strings the validator produces; if Pydantic or the schema changes them, that test
  fails and the parser is updated, rather than the messages quietly degrading to the raw text. A
  structured errors response (path and message as data) would remove the coupling and is the way to
  pin a problem to a row.

**Alternatives rejected.** *Per-item add, move and delete endpoints on a version:* ADR-046's argument,
unchanged. *A copy of `normalize_label` in the browser to flag duplicates as you type:* the rule has
one implementation. *A typed-outline input (indent for subtopics) as the primary editor:* it adds a
second document format the application must define and parse, and paste-JSON already covers bulk entry.
*A board of draggable cards:* worst for typing many items and the heaviest to build, for a job (moving a
subtopic between topics) the outline covers with cut and re-add until it proves not to.


---

## ADR-050 — A saved taxonomy can be edited in place, and removing a row hides it

**Status:** accepted. Amends ADR-046, which said structure is declared by a document and never edited
row by row, and ADR-049, which had every save from the builder create a new version.

**Context.** ADR-046 refused in-place structural edits because a topic or subtopic row is what
questions, question sets and a student's measured weakness point at, and deleting one leaves them
pointing at nothing. The price was that fixing one subtopic name's neighbour meant a whole new version
with new rows, and everything recorded against the old one stayed behind. A professor working on a
taxonomy wants to change it, and knows what they are removing.

**Decisions.**

- **Removal is soft.** A topic or subtopic that is removed keeps its row, its ids and its
  `stable_id`; only its `review_status` becomes `deleted` (a new value of a string column, so no
  migration). Nothing that points at it is checked, warned about or cleaned up: a question, a
  student's weakness and a frozen set still resolve it by id.
- **The tree leaves deleted rows out without its readers knowing.** `CurriculumVersionRow.topics`
  and `TopicRow.subtopics` are filtered relationships, so everything that walks a tree through them
  (the API, generation, coverage, evaluation, validation) sees only what is left. `all_topics` and
  `all_subtopics` are read-only and unfiltered, for the two jobs that must see hidden rows: reviving
  one, and deleting a version for good. The few queries that enumerate a tree without a relationship
  are filtered by hand: the subtopic counts on a version, the sibling names a rename is checked
  against, and the order the adaptive engine walks topics in, so a student is not served a topic that
  was removed.
- **`PUT /api/curriculum/versions/{id}/tree` brings a version to match a tree.** The body is the whole
  tree as it should now be, each row carrying the id it has (or none, if new). Listed rows keep their
  ids and take the new name, description and position; rows no longer listed are hidden. Validity is
  the upload's: the edit is turned into a taxonomy document and judged by the same validator, so a
  refusal reads exactly as an upload's would. A refused edit changes nothing.
- **A returning name revives its row.** A row without an id whose normalised name matches a hidden
  row, or a visible one the edit does not otherwise account for, is that row: two rows may not share
  a `stable_id`, and deleting a row only to create it again would lose its history for nothing.
- **A subtopic cannot be moved to another topic.** Its id must arrive under the topic that owns it.
  A move would change what every question and measurement recorded against it means, which is what
  soft deletion exists to leave alone.
- **The status of a version is untouched.** Editing the active taxonomy changes what generation,
  coverage and students use, immediately. That is the point, and it is why the builder does not ask.

**Consequences, recorded rather than hidden.**

- A question whose topic was hidden can no longer be evaluated or validated: its topic "is not in its
  curriculum version". The question is untouched and returns if the topic does.
- A coverage report, frozen sets included, shows only the rows that are left; a hidden topic's
  questions are no longer in the grid, though `question_count` still counts them.
- A student's stored mastery and weakness for a hidden row stay, unused.
- There is no restore control: adding the same name back is the restore.
- There is no audit trail of what was removed or when beyond the row's status.

**Alternatives rejected.** *Hard delete with a warning:* strands references, which is ADR-046's whole
objection. *A `deleted_at` column:* needs a schema change the project has no tool for (ADR-008), and
the status already says what is needed. *Filtering every query for deleted rows:* the relationships
cover the readers, and touching sixty call sites for the sake of a flag is how one gets missed.
*Reusing `rejected`:* legacy rows already carry it, with a different meaning, and hiding them would
change what old versions show.



---

## ADR-051 — Alembic migrations, and courses as the workspace books and taxonomies belong to

**Status:** accepted. Supersedes ADR-008's "no migration tool".

**Migrations.** `init_db` now owns the schema through Alembic, run in-process (no `alembic.ini`,
no offline mode; scripts under `app/persistence/migrations/`). An empty database is built with
`create_all` and stamped at head, which keeps the test suite fast. A database from before
migrations existed is stamped at `0001_baseline` (an empty revision standing for ADR-008's schema)
and upgraded. A brand-new *table* still needs no migration; a change to an existing table does,
and `verify_schema` names a column added without one.

**Courses.** A `courses` table (`name`, `description`, `owner_id` for roadmap F2). Only `books` and
`curriculum_versions` carry `course_id`; everything else reaches its course through them, and a
question through its curriculum version, which generation always requires. Migration `0002`
moves every existing book and taxonomy into one "Default course".

**Scoping.** The Studio's URLs are `/courses/{id}/...`, and the API client sends that id as
`X-Course-Id`. Routes keep their paths; lists, counts, imports, the approved taxonomy and the
generation default narrow to the course, and a book or taxonomy fetched by id from another course
is a 404. Each course has its own approved taxonomy. Without the header nothing is narrowed, so
scripts and the existing tests see the whole installation.

**Not yet course-scoped, on purpose:** learned type instructions, judge prompts, students and the
single `prod` classroom alias (it follows whichever course last synced it). Courses are not access
control either; F2 owns that.

**Alternatives rejected.** *Path-prefixed API routes:* rewrites every router and the generated
client for no behavioural gain over a header. *A cookie for the current course:* hidden state, and
two tabs would fight over it. *`course_id` on questions:* duplicates what the curriculum version
already says, and touches every place a question is built.

---

## ADR-052 — The model may propose a taxonomy from the professor's brief; only the professor saves one

**Status:** accepted. Narrows ADR-021; implements roadmap F6.

`POST /api/curriculum/drafts` takes what the professor writes -- title and description
(required), audience and level, a "must cover" list (one topic or outcome per line; a pasted
syllabus works), a "leave out" list, and a size (compact ~15, standard ~30, detailed ~45
subtopics) -- and returns an LLM-proposed Topic -> Subtopic taxonomy **unsaved**. The Curriculum
page opens it in the existing builder (ADR-049/050) with a banner naming the model and its
planning notes; closing asks before discarding, and the draft is kept in the browser like any
unsaved work. It becomes a curriculum version only when the professor saves it, through the same
validated upload as a hand-built taxonomy.

**No book is read.** An earlier version drafted from a book's outline; it was dropped because it
copied the book's chapter structure into the taxonomy and tied the course to one textbook. The
professor's intent decides the shape; the books still ground the *questions* later, so a subtopic
no book covers shows up as a coverage gap, not as an error here.

**The instruction** (`app/curriculum/drafting.py`) is subject-neutral and says what the product
does with the result: topics are walked in order, each subtopic costs ~9 reviewed questions, and
a subtopic's description is the query that finds its reading passage. The response schema puts an
`analysis` field first, so the model plans (level, skill areas, dependencies) before it writes
any topic. Duplicate names, over-long fields and empty topics are repaired rather than rejected;
the result is then judged by the normal validator.

**ADR-021 still holds where it matters:** a human decides the curriculum, and there is one
definition of it. What changes is that the app may now *suggest* one.

---

## ADR-053 — No "active" taxonomy: the header selector chooses, and every taxonomy has its own classroom link

**Status:** accepted. Replaces the single installation-wide `prod` classroom link.

The taxonomy selector at the top right is the one place a professor chooses which taxonomy
they are working in; every course page follows it (Questions, Review queue, Generate, Coverage,
Classrooms, Roster). The choice is still stored per course (`approved_at`, ADR-051), so it
survives a reload and is the same in every tab, but the UI no longer calls it "active": there is
no "Make active" action, and a saved taxonomy that is not selected is simply "saved".

What students get no longer depends on that choice. **Each taxonomy has its own stable classroom
link**, `/students/join?taxonomy={id}`, backed by a question-set alias `taxonomy-{id}`.
"Create classroom link" / "Update" freezes that taxonomy's approved questions as a new immutable
snapshot (ADR-036) and points the alias at it; learners already in a run keep their snapshot.
So several taxonomies can be taught at once. `POST /api/question-sets/taxonomy/{id}/sync`
(professor, course-scoped) and `GET /api/question-sets/taxonomy/{id}` (public) implement it.

Old `?set={id}` and `?set=prod` links keep working; the UI no longer creates prod links.

---

## ADR-054 — A course chooses its question types; capabilities follow from them

**Status:** accepted. First step of the grader plan (G0/G3); the graders themselves are not moved yet.

`app/assessment/catalog.py` is the one registry of what the product can assess:

- **Capabilities** (checking abilities, each implemented by a grader) and **question types** (what
  the student answers with) are defined **once, for every subject**. A question type is gradable
  by any one of its `graded_by` capabilities and always needs its `also_needs` ones (the code
  types need Run Python to prove their answer at creation).
- **Subject presets** are the only per-subject data: default ticked types, which groups show
  first, and example questions in that subject's terms.

Creating a course is two steps (design "option D"): subject, then question types. The professor
never picks graders; `capabilities_for(types)` works them out on the server and both lists are
stored on the course (`subject`, `question_types_json`, `capabilities_json`; migration 0003
gives every existing course the Intro Python subject and all seven types).

A type is **offerable** only if it is built end to end -- generated, validated and scored by
this app. Today that is the seven Python types. Short answer, numeric, equation and short
explanation are listed as "Coming soon" and refused by the API.

Generation is held to the choice: `POST /api/questions/generate`, `/generate-batch` and coverage
gap filling refuse a type the course did not choose (422), and the generate screens only offer
the course's types. Calls without a course header are unchecked, as before courses existed.

**Not yet:** changing a course's question types after creation; the taxonomy drafter and the
generator prompts do not read the course's capabilities yet; the graders still live in
`app.validation` and `app.adaptive.scoring` (extraction is G1).

## ADR-055 — Graders are an isolated package; code runs through a switchable executor

**Status:** accepted. Track C of `docs/GENERIC_ASSESSMENT_MILESTONES.md` (C0–C7).

**Context.** Marking lived inside the app (`app.adaptive.scoring`, `app.validation.runner`) and
was Python-only. A subject other than Python needs other kinds of checking (numbers with units,
formulas), and student code must eventually run somewhere safer than a local subprocess.

**Decision.**
- `graders/` is a standalone package: one grader per capability id (`structured.choice`,
  `structured.ordering`, `text.normalized_match`, `code.python.execute`, `code.python.tests`,
  `quantity.units`, `symbolic.expression_equivalence`), each with `check_spec` and `grade`, scoring
  0–1. It may not import `app` (enforced by `tests/graders/test_isolation.py`).
- The app owns question types. `app/assessment/specs.py` is the one translation from a stored
  question to `(capability, spec, answer rewrite)`; `app.adaptive.scoring` reports the result on
  the 0–100 scale. Whether a capability is "built" is read from the registry, never hand-set.
- Code runs through an `Executor`: `LocalExecutor` (a subprocess, not a sandbox) or
  `PistonExecutor` (Piston over HTTP; `docker/piston/`). `EXECUTOR=local|piston` picks one at
  startup (`app/assessment/executor.py`); one shared instance (`graders.get_executor`) serves
  scoring and the authoring checks, and `app/validation/runner.py` is a thin shim over
  `graders.python`.
- A run the executor could not perform at all (sandbox unreachable or refusing) is flagged
  `RunResult.infra_error`; graders raise `ExecutorError` and the app answers 503
  (`CodeExecutionUnavailableError`). It is never scored as a wrong answer or recorded, and its
  internals are logged, not shown to the student.

**Evidence the move changed nothing.** Every stored attempt (345) scores identically through a
frozen copy of the old scorer and the new path (`scripts/replay_grading.py`); 37 synthetic cases
across all seven types agree (`tests/test_grader_replay.py`), also with code run in Piston; all
342 stored questions re-validate with identical reports (`scripts/revalidate_questions.py`).
The oracle runs code with its own frozen copy of the old runner (`tests/frozen_runner.py`).

**Not yet.** The default stays `local` in development; production should set `piston`. Numeric
and formula graders exist but no question type uses them yet (the app cannot generate or map
them), so they stay "Coming soon". AI rubric grading (`semantic.source_grounded`) is not built.


## ADR-056 — The course's subject decides prompts, judge panels and what is learned

**Status:** accepted. Phase 2, S1–S3 of `docs/GENERIC_ASSESSMENT_MILESTONES.md`.

**Context.** Every prompt said "introductory-Python", and judge edits and learned instructions
were global. A Physics or custom course would be generated and judged as Python, and a lesson
from one course's professor would rewrite another subject's generator.

**Decision.**
- A `SubjectProfile` (`app/subjects/`) is built from the course: its subject preset, its question
  types, whether any of them runs code. Generator, judge and judge-learning prompts are functions
  of it; code-only wording and issue codes appear only for code types. The Python profile
  reproduces the shipped prompts byte for byte (`tests/golden/python_prompts.json`).
- Professor judge edits and learned type instructions are stored per **storage key**: the preset
  id (`intro_python`, `physics`, ...), shared by every course on that preset, or
  `custom:<course id>` for a custom subject, which is one course's own. Learning reads only
  reviews and judge outcomes of questions under the same key.
- Each subject's shipped judge panel has its own rubric version (`rubric_version_for`), so
  calibration never pools two subjects' judges; an edit appends a fingerprint as before.
- The subject is found from the question's curriculum version → course, or from the request's
  `X-Course-Id`. No course means Intro Python, which is what every row was before courses.
- A bank re-judge records one rubric version, so it covers one course's questions (all of them
  when no course is named, as before).

**Consequences.** Physics questions are generated and judged with Physics prompts; Python courses
are unchanged. Existing edits and learned instructions belong to `intro_python` (migration 0004).

## ADR-057 — Alembic migrations are the only schema source

**Status:** accepted. Amends ADR-051's "an empty database is built with `create_all`" and "a new
table needs no migration".

**Context.** `init_db` built an empty database with `create_all` and ran `create_all` again after
every upgrade, so a table could exist that no migration creates, and `0001_baseline` was empty. A
move to Postgres would replay only the migrations and silently miss those tables.

**Decision.** `init_db` only runs `alembic upgrade head` (after stamping a pre-Alembic database at
`0001_baseline`). `0001_baseline` now creates the schema as of the last pre-migration commit
(`d5c0fa4`, rendered by autogenerate with the app's TypeDecorators written as plain column types),
so base → head builds the whole schema. Every model change, a new table included, ships as a
migration; `tests/test_persistence.py` runs `alembic check` on a freshly migrated database, and
`verify_schema` now also names a missing table. A repo-root `alembic.ini` lets
`alembic check` / `alembic revision --autogenerate` run against `DATABASE_URL`.

**Consequences.** Tests build each database through the full migration chain instead of one
`create_all`. Databases first built by `create_all` keep their small differences (unused legacy
tables, unnamed foreign keys); they upgrade fine but `alembic check` against them is not clean.

## ADR-058 — A professor reaches only the courses they own

**Status:** accepted. Supersedes the "unscoped means every course" rule in
`app/web/routes/api/deps.py` and the "courses are not access control yet" note on
`ensure_in_course`.

**Context.** Any logged-in professor could open any course, and a request without
`X-Course-Id` read every course's rows. Several by-id routes (topic and subtopic edits,
question evaluations and regenerate, batch runs, calibration, retrieval, and the professor's
student routes) checked no course at all.

**Decision.** `CourseScope` requires the header and loads the course through
`CourseRepository.get_owned`: a course someone else owns is the same 404 as an unknown one,
so a guessed id reveals nothing. A missing header is a 422. Every route that fetches a row by
id checks that row against the scope (`ensure_in_course`, `question_in_course`), and the
cohort-wide reads (calibration, agreement trend, batch-run list, retrieval, roster, class
summary) filter to the course. A student belongs to a course through a session on a set built
from one of its taxonomies. `/courses`, `/courses/overview` and `/courses/{id}` list and open
only the professor's own courses. Ownership is `courses.owner_id`; membership for
co-instructors and TAs comes with task-104. Migration `0009_course_access` gives every
ownerless course to the first user by email (the `0002_courses` rule) and adds
`judge_batch_runs.course_id`.

**Consequences.** The Studio already sends the header from every `/courses/{id}/…` page; a
`CourseGate` in the professor chrome shows "Course not found" when the course 404s. The test
suite overrides `_course_scope` so its older header-less calls stay unscoped, while a request
naming a course still gets the real ownership check; `tests/test_course_access.py` runs without
the override. Judge prompts and learned instructions stay keyed by subject (ADR-056), so two
professors teaching the same subject still share them; that is a separate follow-up.

## ADR-059 — Judge edits and learned rules belong to the professor

**Status:** accepted. Amends ADR-056's "a preset is shared by every course using it".

**Context.** With per-course access (ADR-058), two professors teaching the same preset subject
still shared one row per judge metric and per question type: one professor's judge edit or
learned rule rewrote the other's judges and generator.

**Decision.** `SubjectProfile.personal_key` (`<preset>@<owner hex>`; `custom:<course id>` for a
custom subject) keys judge-prompt overrides, learned type instructions, judge panels, trust
scope and judge learning. `storage_key` still names the subject for the shared style library.
A preset pools across one professor's own courses only. Migration `0010_personal_judges` copies
each shared row to every professor owning a course of that subject.

**Consequences.** The Judges page of one professor never shows or changes another's. A request
without a course (tests only) still reads the bare preset key.

Also under ADR-058: ids carried in query strings and bodies (coverage `set_version_id` and gap
targets, generation version/book/section ids, review subtopic corrections) are checked against
the request's course, and every cross-course 404 reads exactly like a missing row.

## ADR-060 — An account is the isolation boundary for public signup

**Status:** accepted. Extends ADR-058 (per-course access) and ADR-059 (per-professor judges)
to the public signup coming in M3; amends ADR-041's "the student flow needs no credential".

**Context.** Once anyone can register, every account must be treated as untrusted. ADR-058
already scoped professor routes to owned courses, but an audit for M2 found four remaining
hops: `GET /api/counts` counted reviews, learned instructions and students across every
course; `POST /api/question-sets/prod/sync` let any course repoint the one installation-wide
`prod` alias, taking over another professor's prod join link; `?curriculum_version_id=` on the
question list and review queue, and `question_ids` on a judge re-run, were filtered out
silently instead of refused; and every public run/attempt route (`/training-sessions/{id}/…`,
`/attempts/{id}/…`, starting a run) took a bare sequential id, so an edited URL reached another
learner's run, answer keys and email -- and through it another professor's course.

**Decision.** The account is the boundary: what a new account can see or change is exactly
what it created. A course is reached only by its owner (`courses.owner_id`, stamped from the
session on create; a posted owner is ignored); every row is reached through its course; an
id of another account's row -- in a path, query, body or `X-Course-Id` -- is the same 404 as a
missing one, never a 403. A superuser gets nothing extra: no route reads `is_superuser`.
Ownerless rows (`courses.owner_id` NULL, books/taxonomies with `course_id` NULL) are reached
by no account. They are left as they are rather than tightened to `NOT NULL`: owner deletion
is `ON DELETE SET NULL`, unit tests and scripts build course-less rows, and handing orphans to
some account would be a guess on a public instance; every check compares with `=`, which
NULL never satisfies, and the isolation test seeds such rows to keep it that way. The public
student flow stays login-free but not open: run and attempt routes, and starting a run,
require the learner's `resume_token` in `X-Student-Token` and answer 404 unless the run is
that learner's. The prod alias may only be repointed while unset or already serving the
requesting course.

**Consequences.** `tests/test_account_isolation.py` enumerates `app.routes`: every route is
either probed (A's ids everywhere -> 404, empty lists for a new account, A's data unchanged
after the sweep, for a plain account and a superuser) or named in an allowlist with a reason,
so a new route fails the test until it is classified. The Studio's client sends
`X-Student-Token` from the stored learner identity, which the join screen now saves before
starting a run. Still open: classroom links are sequential ids
(`/students/join?set=` / `?taxonomy=`), so a guessed link joins that class; closing it needs
an unguessable join code, which changes every shared link.

## ADR-061 — Public professor registration, with a verified email before LLM spend

**Status:** accepted. Completes the public signup that ADR-060 prepared (M3); supersedes the
"no registration route; the developer account is seeded" notes in `app/auth/` and
`app/web/routes/api/auth.py`.

**Context.** Accounts came only from the development seed and `python -m app.auth.create_user`.
A stranger needs to create an account, prove they own the address, and recover a forgotten
password, and the repo could not send email at all. Once anyone can sign up, the expensive
thing an account can do is spend the installation's LLM and embedder credit.

**Decision.** fastapi-users' own routers are mounted under `/api/auth`: `register`,
`request-verify-token`, `verify`, `forgot-password` and `reset-password`; nothing is
hand-rolled. Register runs `create(safe=True)` and its schema is only email and password, so a
posted `is_superuser`, `is_verified` or `is_active` has no effect. The 12-character rule stays
in `UserManager.validate_password`. Registering emails a verification link at once
(`on_after_register` → `request_verify`); accounts made by the CLI or the seed are created
verified and get none. Links are `PUBLIC_APP_URL/verify?token=` and
`/reset-password?token=`, signed with `AUTH_SECRET_KEY` and valid for one hour.

An unverified account can log in and use the whole Studio except the 14 routes that call the
LLM or the embedder (generation, regeneration, batch generation, coverage gap runs, section
retrieval, AI taxonomy drafts, setup suggestion, saving a setup and starting a round, judge
batch re-runs and polls, instruction and judge relearning, and the review that triggers
relearning). They take `current_verified_user`, which is `current_user(active=True,
verified=True)` with a readable 403 (`email_not_verified`) instead of fastapi-users' bare one.
`tests/test_registration.py` lists them and fails if the app's set drifts. Live questions and
refills in the student flow have no logged-in user; they only run for a classroom with a
question setup, and a setup can only be saved by a verified account.

Email goes through an `EmailSender` (`app/auth/email.py`): `console` logs the message and link
(default in development and test), `smtp` uses `smtplib` with STARTTLS off the request thread
(default in production). Production refuses to start without `PUBLIC_APP_URL`, and with the
`smtp` backend without `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM`. A failed send
is logged, never raised. fastapi-users' error codes are turned into sentences by the shared
HTTP error handler, so the forms show the server's own reason inline.

**Consequences.** Forgot-password and request-verify-token answer 202 whether or not the
address has an account. Register does not: an existing email is a 400
(`register_user_already_exists`), which tells a caller that the address has an account. This
is accepted, as most signup forms do the same; closing it would mean answering every register
with "check your email". Forgot-password still takes measurably longer for a real account (one
password hash), which fastapi-users does too. A password reset deletes every session of the
account. Not here (M4): rate limits, a CAPTCHA, and a per-account LLM quota, so a
verified account can still spend without limit.

## ADR-062 — Long professor actions run as recorded background jobs, behind one queue interface

**Status:** accepted. Amends ADR-030 (judge re-runs are now collected automatically).

Bulk generation and coverage gap fills were one blocking request each, minutes long; question
rounds already ran in the background (`generation_rounds` + `BackgroundTasks`) but nothing
listed them, and a round left `running` by a restart blocked every later round of its
taxonomy. Judge re-runs had an API and no button, and their results waited for someone to call
the poll route.

Now every long action is a job the Studio's header **Jobs** button lists
(`GET /api/jobs`, `docs/JOBS_PLAN.md`):

- Bulk generation and coverage fills answer `202 {job_id}`. Everything that can be refused is
  checked before the 202; the work then runs from a `background_jobs` row (migration `0011`)
  through the same claim-run-record lifecycle `run_round` uses, committing per question. The
  row stores what the old blocking response returned, so the pages show the same results.
  Coverage's process-local "topics in flight" set is replaced by that table.
- Rounds and judge re-runs keep their own tables; `GET /api/jobs` maps all three onto one shape.
- Every route that schedules work goes through `app.jobs.queue.JobQueue`. Today's only
  implementation wraps FastAPI `BackgroundTasks` (in-process, not durable). Submitted functions
  take ids, not live objects, so a durable queue (Huey's SQLite backend was the candidate) is a
  new `JobQueue` plus one dependency override, not a rewrite.
- On startup, jobs and rounds left queued or running are marked failed ("interrupted by a
  server restart"); questions already made stay. This assumes one backend process.
- A `JudgeCollector` thread (started when `JUDGE_BATCH_ENABLED`) polls every unfinished judge
  run each minute, after submission and after a restart alike. One active run per course; the
  Judges page's **Run judges** button confirms the question count first
  (`GET /api/evaluation/rerun-preview`).

- Cancelling records `cancel_requested_at` (migration `0012`); the job's loop checks it after
  each committed question and stops, so nothing paid for is thrown away. A queued job ends at
  once. Judge runs cannot be cancelled: OpenRouter's batch API offers no cancel, only deleting a
  finished batch. Retrying starts a new job for what the old one left undone (bulk generation
  resumes its fixed plan at `start_at`; a coverage fill takes the gaps it did not reach or that
  failed; a round starts the next round; a judge run is submitted again); a background job is
  retried once.
- Book import is a `background_jobs` row too (`book_import`). `POST /books` keeps the quick
  checks (type, size, a JSON document's structure, whether a PDF opens), stores the file and
  answers `202`; extracting a textbook PDF's text, which can take minutes, runs in the job. A
  document refused there leaves neither rows nor its file. A running import cannot be
  cancelled (it is one step) and is not retried (a refused document is refused again); the
  import dialog closes and opens the job's run window instead of waiting on "Validating…".

**Consequences.** A restart loses in-flight generation (marked failed, made questions kept)
rather than resuming it; that is the trade for no extra process. The UI polls (2 s while
anything is active, 30 s otherwise) instead of a push channel. Cancelling takes effect after the
question in flight, which can take a minute with judge calls.

## ADR-063 — The generator learns from memory, once per round, behind safeguards

**Status:** proposed; decisions 1–2 accepted and implemented (m1: a review makes no model
call; `app/feedback/lessons.py` runs at the start of each round) and the duplicate check of
decision 6 (m2: `app/retrieval/duplicates.py`, thresholds calibrated there; facets are m7), and the example retrieval of decision 3 (m3: `app/retrieval/examples.py`; same type required, "style only" and "already in the bank" in the target block), and the episodes of decision 3 (m4: `app/memory/`, table `memory_episodes`, one per review, written on save with every judge's verdict and back-filled by migration 0015; round examples and at most one "rejected because" are read from them, scoped by subject key), and the guidelines and safeguards of decisions 3-4 (m5: `app/memory/guidelines.py`, table `memory_guidelines`; the lesson run asks for add/merge/support/retire operations citing review ids and applies them in code; active only with two distinct reviews or the professor's confirm; comments passed as quoted evidence; output-contract guidelines refused by a deterministic filter; existing rules migrated by 0016, two-review ones active, the rest pending; `refresh_type_instruction` retired; per-round drift check in `app/generation/drift.py` shown on the round strip; guidelines listed with Confirm / Delete on the Judges page, since the instructions page no longer exists), and the retry lessons of decision 5 (m6: the lesson run turns each failed attempt of an approved round question into an episode with `source = "retry"`, shown as "Avoid N: ..." to targets of the same type and subtopic while the question stays approved, deleted with the approval; first-attempt passes counted per round, column added by 0017, on the round strip), and the facets of decision 6 (m7: `app/generation/facets.py`, table `subtopic_facets` by 0018; facets listed by one call per subtopic from the round's background job, never from a request; each target gets a facet its cell's approved or pending questions do not cover, two targets of a cell never share one, and the facet is frozen in the question's spec; a cell with every facet covered gets no target and is named on the round strip as saturated). Amends ADR-033 and ADR-037
(lessons reach the generator before the next round, not the next question). Judge learning is ADR-064. Milestones: `docs/LEARNING_MEMORY_MILESTONES.md` m1–m7. After the 3-round walkthrough: multiple-choice options are shuffled (seeded by the prompt's hash, option-letter references in the explanation relabelled) before any check sees the draft, so answer position is fixed at the source and the drift check of decision 4 is only a safety net (`app/generation/schemas.py::shuffle_options`). Two deterministic checks now fail an attempt inside the retry loop: a code-completion stub with no blank marker or equal (by AST) to the reference solution (`completion_stub_incomplete`), and a prompt with an unclosed ``` fence (`prompt_code_fences_closed`, only on prompts that contain a fence). Decision 6 gains a concept check: for the nearest stored question in the 0.75–0.90 band, one structured call asks whether both assess the same concept the same way; "yes" fails the attempt with "assesses the same idea as: ...", and on the last attempt the question is kept with its soft flag and held for review (`app/generation/review.py::ConceptChecker`, injected from `rounds.py`; skipped without a model).

What we measured on copies of the dev database (2026-10-07/08):

- A reject blocked the review screen: `create_review` ran the generator and judge relearn
  (1 to ~35 LLM calls) before it responded.
- One adversarial comment ("the correct answer must always be option A") became a rule from a
  single review, and every later question obeyed it (16/16). Two other bogus comments were not
  adopted, so the rewriter resists taste but not instructions.
- A clear preference was learned after one round (code in the stem: 2/6 → 5/6 → 6/6).
- `accepted_examples` found an example for 10% of targets and did not filter by question type
  (73% of the examples it returned were another type).
- The duplicate check ignored `content["code"]`, did not run on rounds, and at 0.85 caught 2 of
  14 professor "too similar" rejects. With code included, 0.75 catches 9/14 and flags 17% of
  approvals; ≥ 0.90 is near-verbatim (3% of approvals).
- Better examples alone did not reduce retries in 24 generations; retries came from the judges.

Decision — the generator's learning loop:

1. **A review only records.** Saving a review writes the review, its outcome and an episode.
   It makes no LLM call; the screen moves on at once.
2. **Lessons run once per round,** in the round's background job, before it generates, over the
   reviews since the last run.
3. **Two memories, scoped by subject key and question type.**
   - *Guidelines* (semantic): short rules, all active ones sent with every generation. The
     lesson run asks for edit operations (add, merge, support, retire) citing review ids — never
     a rewritten list.
   - *Episodes* (episodic): reviewed questions with the professor's verdict, reasons and
     comment, plus retry lessons. Retrieved per target: same question type required, then exact
     subtopic × difficulty, then same topic, then embedding similarity; no two near-identical
     examples; the nearest existing questions shown as "already in the bank".
4. **Safeguards.** A guideline is active only with ≥ 2 distinct supporting reviews or the
   professor's confirmation. Comments are quoted evidence, never instructions; guidelines about
   the output contract (answer position, option count, fields) are refused. Each round is
   checked for drift (answer-position spread, option count, stem length). Deleting a review
   deletes what was learned from it.
5. **Retry lessons.** A failed attempt and the reason it failed become an episode only when the
   professor approves the final question.
6. **Duplicates.** Embeddings include the code; an exact match or cosine ≥ 0.90 fails the
   attempt with the similar question quoted; 0.75–0.90 keeps it with the soft flag; on the last
   attempt a duplicate is kept with the flag, not dropped. Each target gets a facet of its
   subtopic the cell has not covered; a cell with every facet covered is reported as saturated.

**Consequences.** Generation outside rounds (single question, live) uses the memory as of the
last lesson run. A rule now needs two reviews, so a genuine one-off preference waits for a
second example or a click. Existing learned rules are migrated as pending unless two reviews
support them. Acceptance is `scripts/simulate_review_loop.py` with adversarial reviews: the
option-A rate stays near chance, compliance with the scripted standard is at least today's,
and first-attempt pass rate rises across rounds.

## ADR-064 — Judges learn from memory on both sides of their decisions, frozen per round

**Status:** accepted. Decisions 1–5 implemented (m8: `app/calibration/scorecard.py`,
`GET /api/judges/scorecard`; agreement, Cohen's κ and a Wilson 95% range per judge; difficulty
and subtopic scored against the professor's confirmed values on every review; retries and drops
attributed from `generation_attempts`; the table is on the Judges page. m9: each round keeps up
to 2 judge-failed drafts as audit items; agree = confirmed objection, disagree = false alarm;
episodes use `source=audit`. m10: only a clear judge failure retries — difficulty two bands
off, no subtopic overlap, or a blocking issue code; a one-band / overlapping / advisory miss
is kept with a note. m11: `app/evaluation/judge_memory.py`; each judge's prompt is the shipped
text plus `judge:<metric>` guidelines plus the nearest episodes; the lesson run distils judges
first and freezes a snapshot on the round; a snapshot is promoted only when held-out agreement
does not drop and the known-bad pass rate does not rise; panel versioning keys on the snapshot
id; `refresh_judge_prompt`'s rewrite is no longer part of the lesson run). Supersedes ADR-039's
rewrite-and-gate learning; keeps its held-out check. Milestones: `docs/LEARNING_MEMORY_MILESTONES.md`
m8–m11. Routing fix after the 3-round walkthrough: a review is evidence for the difficulty or
subtopic judge only when the professor's confirmed value differs from the judge's or that
judge's reason is cited; issue reasons and unattributed reject/edit comments go to the issues
judge; agreements are retrievable past cases, never distilled (`episode_teaches` /
`episode_confirms`). Each judge's distillation prompt names its scope, and a difficulty or
subtopic guideline that is not about difficulty or topic is refused like an output-contract rule.

Of 222 routed reviews, judges raised 67 false alarms and 27 misses. In rounds, a draft a judge
fails is retried or dropped and never reviewed, so the most common judge mistake is invisible
and shows up only as retries. Learning started after 5 disagreements per judge and a ~16-call
held-out gate; an 18-review simulation taught no judge anything.

Decision:

1. **Measure first.** A per-judge scorecard: agreement with a 95% range, kappa, misses, false
   alarms, flag rate, and the retries and drops each judge causes. Difficulty and subtopic are
   scored on every review against the professor's confirmed values.
2. **Feedback on both sides.** Each round puts up to 2 judge-rejected drafts in the review queue
   as an audit; the professor's agree / disagree is a feedback record for that judge.
3. **Soft-fail when borderline.** Only a clear failure causes a retry (difficulty two bands
   off, no subtopic overlap, a blocking issue code); a borderline one goes to the queue with
   the judge's note.
4. **MemAlign memory per judge.** Prompt = shipped prompt + active guidelines + the nearest
   past cases for that judge. Guidelines are edited, need two supporting reviews, and come
   from one distillation call per judge per round.
5. **Order and freezing.** The lesson run updates judges before the generator; a round uses one
   judge memory snapshot throughout; a snapshot is promoted only if held-out agreement does not
   drop and the known-bad pass rate does not rise. Trust and calibration key on the snapshot.

**Consequences.** The professor reviews up to 2 extra audit items per round. Some borderline
questions reach the queue that a stricter gate would have dropped. Judge prompts vary per
question within a fixed snapshot, so the panel identity is the snapshot, not the prompt text.

## ADR-065 — Round questions are solved blind, and a retry sees the draft it corrects

**Status:** accepted. Implemented: `app/generation/solve.py` (`BlindSolver`), the `blind_solve`
check in `RoundReview`, `questions.solve_flag` (migration `0021_solve_flag`), the review-card
banner; `complete_structured(..., history=...)` in `app/llm/client.py` and the multi-turn loop
in `app/generation/attempts.py`; judge rubric `question-metrics@2`.

Professor reviews of round questions found wrong keys, two correct options and missing
information that no check caught: the answer check executes code only, and the issues judge
does not run in rounds. On 49 labelled questions (19 flawed, 30 good), two small models solving
each multiple-choice question without its key -- Claude Haiku 4.5 and DeepSeek, zero-shot --
flagged about 14 of the 19 flawed and 1 of the 30 good; few-shot examples made it worse, and
Chain-of-Verification caught no more at 6.5 calls a question. A repair that saw the flawed
question and the solver's finding fixed 3 of 3 wrong keys and missing information, and no
ambiguity. Retries, however, sent only the original prompt plus the correction: the generator
never saw the question the correction was about.

Decision:

1. **Blind solve in the round loop.** Each multiple-choice and true/false round question is
   answered by `BLIND_SOLVE_MODELS` (default the two above) at temperature 0, without its key
   or explanation. A solver that picks another answer, or finds zero or several correct
   options, fails the `blind_solve` check: the finding is the correction. On the last attempt
   the question is kept with `solve_flag`, held for the professor and never auto-approved,
   because about one good key in thirty draws a disagreement. An unavailable solver is skipped.
2. **Retries are a conversation.** A retry sends the original request, the rejected draft as
   the model's own turn (as the checks saw it: shuffled options, key, explanation), then the
   correction. A reply that was not a question is asked again with a note.
3. **Prompts say what they mean.** The audit of every round prompt fixed: the issues judge was
   told code in a multiple-choice question had run; "plausible alternatives" without "the
   others definitely wrong"; overlapping difficulty bands and "a full level away";
   `ambiguous` overlapping `poor_distractors` (now one code, blocking); internal check names
   in corrections; learned guidelines about what their component cannot see or control
   (difficulty labels, citations, the bank), now refused. The judge rubric is
   `question-metrics@2` so calibration never pools old and new verdicts.

**Consequences.** Two more cheap calls per multiple-choice attempt, and roughly 1.5-2x more
input tokens per retry. Code that does not compile inside a question (Q246, Q257) and exact
output (Q357) are still not caught: solvers read code charitably; a compile-and-run check of
code in stems and options is the next step. Live student generation does not blind-solve yet:
it serves before review, so holding would change that flow. Ambiguity is flagged but rarely
repaired; it is left to the professor.

## ADR-066 — One `POST /generation-runs` over two generation pipelines

**Status:** accepted 2026-10-14 (Task 12). Implemented in Task 13: `app/web/routes/api/generation_runs.py` (the job bodies already live in the route modules, and `app.generation` must not import `app.web`, so there is no `app/generation/runs.py`).

The plan assumed the seven generation endpoints share one pipeline. Traced to the generator,
they share the bottom layer only: every path builds a `QuestionSpec`
(`build_question_spec`), calls `BaseQuestionGenerator.generate_one`, stores a `QuestionRow`,
records the evaluation under a run id and commits per question. Above that there are **two
orchestrators**, not one:

- **Plain** -- `GenerationService._generate_specs` (`app/generation/service.py`): generate with
  validator retries, then the four `JudgeMetricId` judges once, after the fact. Used by
  `/questions/generate`, `/questions/{id}/regenerate`, `/questions/generate-batch` and
  `/coverage/generation-runs` (one `generate_batch` call per gap target).
- **Round** -- `GenerationService.generate_round_question` driven by `rounds._generate_round`:
  judges, custom rules, duplicate and concept checks and blind solve run *inside* the retry
  loop; a question that still fails is dropped, not stored; hard cells are two-step; style
  facets, memory lessons and trust routing apply; progress lives on `GenerationRoundRow`, not
  `BackgroundJobRow`. Used by `POST /rounds` (and round 1 from `POST /question-setups`).

`/questions/batch-plan` and `/questions/generation-plan` generate nothing; they are free
planners.

### Old endpoint → target kind

| Old endpoint | Kind | Pipeline | Runs as | Cost per question (calls) | Response today |
|---|---|---|---|---|---|
| `POST /questions/generate` | `chunks` (each chunk `{difficulty: 1}`, one type) | plain | **inline, 201** | ≤3 gen + 4 judge | `GenerateQuestionsResponse` |
| `POST /questions/generate-batch` | `chunks` | plain | job `bulk_generation`, 202 | ≤3 gen + 4 judge | job result `GenerateBatchResponse` |
| `POST /questions/{id}/regenerate` | `regenerate{question_id, feedback}` | plain + feedback | **inline, 201** | ≤3 gen + 4 judge | `RegenerateQuestionResponse` |
| `POST /coverage/generation-runs` | `gaps` (MCQ only) | plain, per target, + retrieval + dedup flag | job `coverage_fill`, 202 | 1 query embed + ≤3 gen + 4 judge + dedup embed | job result `GenerationRunResponse` |
| `POST /rounds` | `setup_cells{setup_id, size}` | round | `GenerationRoundRow`, 202, polled at `GET /rounds/{id}` | per attempt: gen (×2 hard) + enabled judges + custom rules + 2 blind solve + 1 concept, ≤3 attempts; + facets and lessons once per round | `StartRoundResponse` |
| `POST /questions/batch-plan` | `dry_run` of `chunks` | -- | inline, free | 0 | `BatchPlanResponse` |
| `GET /questions/generation-plan` | totals → `dry_run` of `chunks`; chunk listing → `GET /chunks` | -- | inline, free | 0 | `GenerationPlanResponse` |

Other differences the new endpoint must keep:

- **Guards.** `chunks`: question types allowed, chunks and curriculum in course. `gaps`:
  subtopics in course, MCQ allowed, refuses a topic with a run in flight. `setup_cells`: setup in
  course, one active round per taxonomy, a round with no targets is a 422, never committed.
  `regenerate`: question in course, a single recoverable source chunk.
- **Retry.** The Jobs panel retries `bulk_generation` from `start_at` and `coverage_fill` from
  its failed targets (`app/web/routes/api/jobs.py`). Rounds have no retry; the next round is it.
- **Retrieval.** `gaps` skips a target with no chunk above `MIN_CHUNK_SCORE`; rounds fall back to
  the subtopic's evidence chunk. Kept as is.

### Decision

1. **One endpoint, two pipelines.** `POST /api/generation-runs` dispatches by kind; the plain and
   round orchestrators are not merged. Merging would either add in-loop judging and blind solve
   to every plain run (≈2-3x the calls) or drop them from rounds (the checks ADR-063/065 added
   for measured failures).
2. **Request.** One kind per run, a discriminated union; no caller mixes kinds.
   ```
   { dry_run: bool = false,
     target: {kind: "chunks", chunks: [ChunkRequest] | whole_book: {book_id, easy, medium, hard, question_types},
              curriculum_version_id?, seed?}
           | {kind: "gaps", targets: [{subtopic_id, difficulty}]}
           | {kind: "setup_cells", setup_id: int, size?: int}
           | {kind: "regenerate", question_id: int, feedback: str} }
   ```
   `whole_book` keeps the whole-book shorthand so a client never sends 800 ids.
3. **Every run is queued (202).** `chunks` → `bulk_generation`, `gaps` → `coverage_fill`,
   `regenerate` → a new `regeneration` job kind, `setup_cells` → a round. This moves
   `/generate` and `/regenerate` off the request: today they hold the request open for
   ≈10 s per question (only `proxyTimeout: 600_000` in `frontend/next.config.ts` keeps a
   long `/generate` alive), are lost if the professor leaves the page, and never show in
   Jobs. Response:
   `{kind, job_id, round_id?}`; `job_id` is `job-N` or `round-N`, as `GET /jobs` lists them,
   and rounds keep `GET /rounds/{id}` for progress. A regeneration has no retry in Jobs.
4. **`dry_run`** returns `200 {planned[], totals}` with no model call and no row:
   `chunks` = today's `compile_chunk_requests` totals; `gaps` = one question per target, no
   retrieval; `setup_cells` = `plan_targets`, which only reads (style draws are random, so the
   run may pick other styles for the same cells); `regenerate` = one question. Totals are call
   counts for the first attempt of each question, as `batch-plan` reports today -- no prices;
   `max_attempts_per_question` bounds the retries, and a round's `judge_calls` is `null` (its
   judges are the setup's, run inside the loop). The route needs a verified email even for
   `dry_run` (`SPENDS_LLM_CREDIT`).
5. **The chunk picker** loses `GET /questions/generation-plan` for `GET /chunks/outline?book_id=`:
   each chunk's summary and `existing_question_count`, without its text (`GET /chunks` carries
   the full text, too heavy for a picker over every book). The heading grouping moves to the
   client, with the same rule and chapter ids. The single and regenerate screens wait on their
   job (`waitForJob`) and read its stored result, so their flow is unchanged.
6. **Out of scope.** `POST /question-setups` keeps starting round 1 itself; live student
   generation (`app/generation/live.py`) and refill are not professor runs and are untouched.
   `POST /question-sets/prod/sync` is removed in Task 15 with its unused frontend hook
   (`useSyncProdQuestionSet`, no consumer).

**Consequences.** The single and regenerate screens must poll a job instead of reading a 201 body
(Task 14). Test scenarios of the five old generation routes are rerun through the new one
(Task 13). The two pipelines remain, so a fix to judging still has to land in the right one.

## ADR-067 — Every signed-in account can change model settings, unless the instance says otherwise

**Status:** accepted 2026-10-30. Supersedes Task 42's admin-only rule for test, save and reset.

**Context.** Task 42 let any professor read the model settings but kept Test, Save, Reset and the
route toggle for superusers, because they change what the whole instance spends money on. Locally
there is one professor, the seeded `dev@local.test` account is not a superuser, and so the
Settings link was hidden from the only person using the app.

**Decision.** `MODEL_SETTINGS_ADMIN_ONLY` (default `false`) decides it. Off, any signed-in account
can test, save and reset every role and switch the route, and the sidebar shows the Settings link
to everyone. On, Task 42's rule returns: `require_admin` answers 403 `admin_required` and
`GET /api/settings` reports `can_edit: false`, which the page already shows as a read-only notice.
The test-before-save token is unchanged either way.

**Consequences.** With open registration (ADR-058's untrusted accounts) and the flag off, a
stranger's account could repoint a role's base URL and key, sending course content to their
endpoint and spending on the instance. Production must set `MODEL_SETTINGS_ADMIN_ONLY=true`.

## ADR-068 — Seven providers behind one OpenAI-compatible client, with a default and per-role overrides

**Status:** accepted 2026-10-30. Supersedes the OpenRouter/Azure route toggle (Task 44 follow-up).

**Context.** The route toggle offered two endpoints, both configured only in `.env`. Professors
want to use the key they already have (OpenAI, Anthropic, xAI, DeepSeek) or a local endpoint,
and to set it up on the Settings screen rather than by editing `.env`.

**Decision.** `app/llm_providers.py` lists OpenRouter, Azure OpenAI, OpenAI, Anthropic, xAI,
DeepSeek and `custom` (any OpenAI-compatible URL). All speak the OpenAI chat API, so the existing
client serves them; Claude goes through Anthropic's OpenAI-compatible endpoint and asks for fenced
JSON because that endpoint ignores `response_format`. Each provider's URL, key and default chat
model come from `.env` and can be saved on the Providers pane (row `provider.<id>`, key encrypted
like a role's), after one test call. `LLM_ROUTE` / the saved route names the default provider:
every role without its own provider uses it and its default model. A role that picks a provider
uses that provider's URL and key; it chooses only the provider and model. Embeddings fall back to
OpenRouter when the default provider has no embedding model.

**Consequences.** Providers without a native OpenAI-compatible API (Gemini, Bedrock) need `custom`
or a gateway. Azure's model list is not read (deployments are only listed by its management API),
so its model is typed. Per-role URL and key fields left the UI; a role that stored them before
keeps using them until it is saved again (which clears both) or reset.

## ADR-069 — Question setup is type-first: course, AI fit, subtopic overrides

**Status:** accepted 2026-11-02. Replaces the per-subtopic style approval of the Set up questions
dialog (docs/QUESTION_SETUP_PLAN.md, step 2). Task-138; the hide-on-turn-off half is task-139.

**Context.** Step 2 showed one subtopic at a time with the whole library under made-up headings
("Concept questions", "Code tracing", ...). A professor who did not want a kind of question had
to skip it in every subtopic, the headings were not the course's question types, and nothing
connected the dialog to the types the course allows (ADR-054).

**Decision.**
- **Type first.** Step 2 lists the course's question types, each with a switch, its styles and the
  difficulties they cover. A scope rail picks the whole course (default) or one subtopic.
- **Three layers** decide a subtopic's styles: (1) course on/off per style; (2) the AI
  suggestion's `style_ids` for the subtopic, intersected with what the course has on; (3) optional
  subtopic overrides (added / removed). Course changes reach every subtopic; a subtopic edit stays
  local and is marked Custom, with Reset to course. A subtopic can only use styles the course has
  on. A type switch turns all its styles on or off.
- **Storage unchanged.** Save still sends `approved_styles`, the resolved set per subtopic. On
  opening an existing setup the layers are derived: course-on = the union of saved styles; per
  subtopic, base = suggestion ∩ course-on, added = saved − base, removed = base − saved. A new
  setup starts with every library style of an allowed type on. No new column
  (`frontend/.../questions/setup/setup-state.ts`).
- **Allowed-type gate.** Only `course.question_types` are usable. Other library types are listed
  greyed ("Not allowed in this course") with an inline "Allow for this course", which saves the
  course's types through the same `PATCH /api/courses/{id}` as course Settings. A blocked type's
  styles stay remembered in course-on and come back when it is allowed again.

**Consequences.** Overrides are derived, not stored, so re-enabling a course style can re-add it
to a subtopic the professor removed it from in an earlier session (accepted). The suggestion only
covers allowed types, so a type allowed from the dialog is on for the course but in no subtopic
until added locally or re-suggested. Turning a style off does not touch questions already written
in it; hiding them (a new `HIDDEN` status, not `REJECTED`) is task-139.

## ADR-070 — Turning a style or type off can hide its questions: a `HIDDEN` status, not a reject

**Status:** accepted 2026-11-02. Task-139, the second half of ADR-069.

**Context.** Turning a style off (ADR-069) or disallowing a type in course Settings (ADR-054)
stops new questions, but the approved questions already written in it are still served. The
professor needs a way to withdraw them without deleting them, and without teaching the round
planner that the style is bad: `rounds.style_rejects` halves a style's draw weight per
`REJECTED` question and drops it at two.

**Decision.**
- **A new status**, `QuestionStatus.HIDDEN` (`app/domain/enums.py`, revision
  `0032_hidden_question_status`). Only `APPROVED` becomes `HIDDEN` and only `HIDDEN` goes back
  to `APPROVED`. `questions.status` is a plain `VARCHAR`, so the upgrade changes no schema; the
  downgrade turns hidden questions back into approved ones.
- **Every status read was decided, not defaulted.** Hidden is excluded wherever `APPROVED` means
  "may reach a student" (`StudentBank`, `is_servable`, set membership and cell candidates, new
  sets' `approved_question_ids`, coverage and overview counts), from round cell counts, facet
  coverage, generator examples and memory examples (the next round refills those cells), and
  from `style_rejects` (it reads `REJECTED` only). It is included where the question still exists:
  the bank listing's audit filter (`_IN_BANK`) and dedup candidates, since it can be shown again.
- **Scope.** The whole course means every question of the course with that style or type; a
  subtopic means questions *tagged* with it, as serving reads them. Status is per question, so
  hiding in one subtopic also hides a question tagged with a second one.
- **API.** `GET /api/question-visibility` returns approved and hidden counts per style and per
  type for the course, and per subtopic x style x difficulty for one taxonomy;
  `POST /api/question-visibility` hides or shows by `style_ids` or `question_types`, optionally in
  one `subtopic_id`. Both are course-scoped (`X-Course-Id`) like every professor route.
- **UI, from the prototype** (`app/experiments/question-types/toggle-dialog.tsx`). Turning a style
  or type off where approved questions exist asks "Stop new questions" (default) or "Also hide
  the N existing questions from students", with the levels that would fall below target;
  turning one back on where hidden questions exist asks "Show the N hidden questions to students
  again" (default) or "Keep them hidden". In the setup dialog the choice applies when confirmed,
  like "Allow for this course"; in course Settings it applies after Save succeeds.

**Consequences.** Cancelling the setup dialog after hiding does not unhide; turning the style
back on offers it. The hidden count offered on turn-on is what the database holds for that scope,
not what this session hid, so questions hidden earlier or from Settings are offered too. Questions
with no `style_id` (written before setups) are hidden only by type, from Settings. A hidden
question that was auto-approved and never reviewed still appears in the review queue, as an
approved one does; approving it there shows it again.

## ADR-071 — No open write transaction across a model call

**Context.** SQLite allows one writer at a time. A round target and a live-question job ran as one
transaction: example retrieval wrote `question_embeddings` cache rows (flushed, not committed),
then generation, the judges, the blind solvers and up to three retries ran before the target
committed. The write lock was held for 20-60 s, so professor reviews and student answers waited
out the driver's 5 s timeout and failed with `database is locked`, surfacing as an unknown 500
(TASK-140).

**Decision.**
- A generation unit runs in phases: **read** (target, chunk, spec, examples, cache warm-up), then
  **commit**, then **model calls** with no pending writes, then one short **write** transaction
  for the question, its evaluation and flags. `rounds._generate_round` and `live._generate`
  commit at the end of the read phase.
- Code that runs between model calls must not write. `QuestionEmbeddingStore.embed_with` takes
  `persist=False` for that; the round's `DuplicateChecker` uses it (`persist_cache=False`).
  Vectors it skips are cached the next time example retrieval embeds them, in a read phase.
- `tests/test_write_lock_discipline.py` enforces the rule: at every fake LLM and embedder call a
  second connection must be able to take the write lock (`BEGIN IMMEDIATE`). New generation
  paths should be added there.
- A lock error that still happens is a `503 database_busy` with `Retry-After: 2`, not a 500
  (`app/errors.py`; the Postgres lock and serialization SQLSTATEs are included for later).
  `DATABASE_BUSY_TIMEOUT_SECONDS` (default 15) replaces the driver's 5 s wait on SQLite.

**Consequences.** A round's duplicate check may re-embed a stale candidate on each attempt instead
of reading it from the cache; embeddings are cheap next to the model calls. A target's
examples and cache rows are committed even if its generation then fails, which is harmless
(they are reads and a cache). WAL mode was not adopted: it lets readers run beside a writer but
does not let two writers overlap, so it would not have fixed this, and it is a pragma (app code
stays portable to Postgres, where the same rule avoids idle-in-transaction connections).

## ADR-072 — Editing a question setup opens on what was saved; only a new setup asks the AI

**Context.** ADR-069's dialog asked the AI for a suggestion on every opening, including "Edit
setup". Editing therefore waited on and paid for a model call, replaced the saved
`cell_targets` with the new suggestion's on Approve, and computed "Custom" against a suggestion
that could differ each time.

**Decision.** Only a new setup calls `POST /api/setup/suggest`. Editing opens on the saved setup:
its `approved_styles` and its `cell_targets`, sent back unchanged. Each subtopic's saved styles
are its fit (in place of the AI fit of ADR-069's three layers), so nothing reads Custom on
opening. Course switches still reach every subtopic: off removes a style everywhere, and a style no
subtopic had (`SetupLayers.baseline`) turned on reaches them all.

**Consequences.** Editing shows no "Suggested" badges or AI reasons. A subtopic added to the
taxonomy after the setup was saved starts with no style (flagged; Approve waits for one) and no
targets. There is no "ask the AI again" in edit; making a new suggestion means a new setup.

## ADR-073 — Question prompts are light Markdown, rendered by one `PromptText`

**Context.** Pages showed `prompt` as plain text, yet 108 of 440 stored prompts already held
backticks and some held fenced code, so students saw literal `` ` `` and ```` ``` ````. The
generator had no rule on how to lay a prompt out.

**Decision.** `prompt` stays a string; it is Markdown. `frontend/src/components/prompt-text.tsx`
renders it everywhere question text is shown (react-markdown with GFM tables and KaTeX math,
`skipHtml`, no images); `variant="preview"` flattens it for clamped rows. The generator's system
prompt (`prompt_style` in `app/generation/principles.py`) adds layout rules every course gets
(task first, setup in its own paragraph, bullets only for several requirements), plus backticks
only for courses with code types and LaTeX only for courses with `numeric_response` or
`equation_response`. A snippet goes in the draft's `code` field when the type has one, never also
in the prompt.

**Consequences.** No schema change or migration; plain-text prompts render as before. A literal
`$` pair in prose would render as math, so the rules ask for `\$5`. The alternative, structured
`task` / `requirements` fields, was not adopted: it needs a schema change for every question type.

## ADR-074 — A course is created by name, then set up by chatting with the course assistant

**Status:** accepted. Amends the "subject, then question types" creation step of ADR-054.

**Context.** The New course dialog asked for a subject, but only Intro Python had a style
library, so every other choice was "Coming soon": a question with one possible answer. The
course assistant already had the tools to draft curricula and recipes.

**Decision.**
- The dialog asks for a name and an optional description, then opens the course's assistant
  page (`/courses/{id}/assistant`): saved chats, the conversation, and the setup steps, each of
  which can be handed to the assistant. The side panel on every other course page shows the same
  conversation (`AgentProvider`). The server stores the legacy subject until the assistant sets
  one.
- `PATCH /api/courses/{id}` accepts `subject` while the course has no questions and no styles of
  its own (both are stored under the subject's key, ADR-056); without `question_types` the course
  takes the new subject's defaults. The agent's `set_course_subject` calls it behind approval.
- `draft_style` (`app/styles/drafting.py`) drafts a style from the professor's words and runs the
  course-style checks on it, with one repair retry. It saves nothing; `save_style` saves on
  approval. A custom course's styles use the prefix `c<course id>`; a course with a library uses
  the library's prefix.
- The agent's instructions carry the new-course workflow. Drafts (curricula, styles, recipes)
  stay in the chat; only an approved one becomes structured rows.

**Consequences.** Subjects without a library are usable once the assistant has drafted styles;
the setup checklist blocks question setup only when the course has no style at all. Chats are
saved per course (ADR-075).

## ADR-075 — Course assistant chats are saved in the app, per course and professor

**Status:** accepted.

**Context.** A reload lost the conversation, and setting a course up runs over several sessions.
CopilotKit's own thread list (`useThreads`, the threads drawer) needs its paid cloud service, and
giving the chat a `threadId` makes it reconnect to a server-side thread the relay does not keep.

**Decision.**
- Table `agent_threads` (migration 0033): the AG-UI thread id, `course_id`, `owner_id`, a title
  (the first user message) and the chat's AG-UI messages as JSON. `GET/PUT/DELETE
  /api/agent/threads[/{id}]`, scoped to the request's course and the logged-in professor.
- The panel saves the whole message list after every run, under the agent's thread id; opening a
  chat puts its messages back on the agent. The panel opens on the latest chat.
- A tool call still waiting for an approval when the chat was saved is dropped on reopen: its
  approval card is gone, and a model refuses a history with an unanswered call.
- A thread is a scratch pad. What the professor approves in it is saved by the agent's tools as
  the app's own rows; nothing reads a thread's messages back except the panel.

**Consequences.** One more table per course; a conversation over 5 MB of JSON is refused rather
than truncated. A pending approval does not survive a reload; the agent asks again.

## ADR-076 — Files are attached in the chat, and what the model reads is decided per file

**Status:** accepted.

**Context.** Professors expect to attach files in the chat (paperclip, drag and drop, paste), as in
ChatGPT. The "+" menu instead opened the Contents uploader. Sent as CopilotKit attaches them, a
document would reach Pydantic AI as a URL the model provider cannot fetch.

**Decision.**
- The chat's `attachments` are on in the side panel and on the assistant page; `onUpload`
  (`components/agent/chat-attachments.ts`) decides what each file becomes before it is sent:
  a format the app imports (PDF, Word, PowerPoint, ...) is uploaded as course material through
  `POST /api/books`, like the Contents uploader, and sent as a reference (`kind: course_material`,
  the import job id); a small text file (.txt, .md, .csv, .json, .yaml, .tex, up to 2 MB) is sent
  as its text (`kind: text_file`); an image is sent as the image; anything else is refused with
  the formats that work.
- The agent route rewrites the tagged parts before the run (`app/agent/attachments.py`): course
  material becomes a note naming the file and its import job; a text file becomes its text, cut
  at 60,000 characters. Images pass through for a model that can see them.

**Consequences.** Attaching a book imports it at once, whether or not the message is sent; it is
course material like any upload. The model cannot read a book until its import finishes; it
reads it through the course's tools, as before.

## ADR-077 — Curricula and the agent work inside a stated boundary of what can be made

**Status:** accepted.

**Context.** Drafting a curriculum from a syllabus turned every syllabus item into a subtopic,
including ones no tutorial block can teach and no question type can check (work in an editor or
engine, version control, profiling, demos). Neither the drafter nor the agent was told what the
app can make.

**Decision.**
- `app/curriculum/capabilities.py` states the boundary for any course: new tutorial recipes and
  question styles can be drafted at any time, but each is built from fixed parts -- the tutorial
  renderers and tools, and the question types built end to end -- and work in outside software,
  practical skills, demos and projects, prose (while no written-answer type ships) and code in
  languages other than Python are outside it. The lists are read from the live catalogue, and no
  subject is named.
- The curriculum drafter's request opens with it; a subtopic must be teachable and checkable
  within it. Parts outside go to `out_of_scope` (returned by `POST /api/curriculum/drafts` and
  `propose_curriculum`), and only the understanding behind them can be a subtopic.
- The agent reads it with `app_capabilities` before drafting a curriculum, style or recipe, and
  always tells the professor which syllabus parts stay outside the app.

**Consequences.** A mostly hands-on course gets a thinner curriculum and a visible list of what
it leaves out. The boundary moves by itself when a question type or renderer ships.

## ADR-078 — A course is set up through one design the professor reviews and revises in chat

**Status:** accepted, implemented. Superseded in part by ADR-081 (style drafts and generation).

**Context.** Asked to set up a course from a syllabus, the agent asked to approve a curriculum
shown only as topic headings, listed the app's question types and a subject's unrelated
library styles, and said nothing about how any subtopic would be taught or checked. Professors
rarely accept a first version, so a setup has to be revised by talking, not redone.

**Decision.**
- `app/course_design/` proposes a *course design*: the curriculum, a small set of question
  styles and tutorial recipes (existing ones reused when they fit the subject, new ones only
  where several subtopics need them), and which of them each subtopic uses. The chat agent is
  the planner and builds it with one tool per step, all on one `design_id`: `design_curriculum`
  (inside the boundary, ADR-077), then `suggest_styles` and `suggest_recipes` (called in the
  same turn, so they run side by side), then `show_design` to show it. Each step is one
  structured model call the agent can run again on its own later, so a change re-runs only the
  step it is about; `draft_style` and `draft_recipe` make one item when the agent needs it. A
  single service that ran every step was tried first and dropped: the agent could not run or
  repeat one step without the others.
- A reused style or recipe is shown under a name in this course's terms, with the name it was
  written under beside it ("Reused: ..."), so a library item made for another course does not
  confuse the professor; what it generates is still the reused item's own wording.
- The plan is checked in code: unknown ids are treated as new, a style needs an offerable
  question type and a recipe a tutorial renderer, unused items are dropped, and every subtopic
  ends with at least one style and one recipe (the most used ones when the plan left it out).
- A design is kept in the process for four hours under one id that every step updates in
  place, each writing only its own part under a lock, so the two suggesters running together
  never lose each other's work. Redrafting the curriculum (`draft_taxonomy` gained `current` and
  `change`) keeps the styles and recipes but clears which subtopic uses them, so both are
  suggested again; approval refuses a design until both are. Nothing is written until approval.
- The chat shows the design as a card (`design-card.tsx`, rendered for `show_design` only): a
  summary line, a table of styles
  (how students are checked) and of recipes (how they are taught), every topic and subtopic with
  what it uses, and what stays outside the app. Each row has Change (an inline box) and Remove,
  topics have Change, and the card has a box for any other change and Approve design; each
  sends a follow-up the agent turns into a revision of that part. The agent's own reply is two
  lines at most and never repeats the card.

- `approve_course_design` (approval-gated) saves the design: the curriculum as designed, each
  new recipe drafted from the name and summary the professor saw (one model call each), and the
  design's recipes approved for the new curriculum. New styles are drafted but not saved: the
  agent offers each with `save_style`, whose approval card shows that style's example questions
  with Approve and Reject, so no style reaches students unseen. A draft that still fails its
  checks is reported, not offered. Each subtopic comes back with its saved and pending style
  ids; the agent passes the saved ones as the question setup's styles. The approval card shows the
  design from the chat's own `propose_course_design` result: counts, the new styles and recipes,
  and the model calls making them costs. The design itself is shown as Markdown, not a widget.

**Consequences.** Designs are lost on a backend restart; the professor asks again. New recipes
are saved without a sample block; the professor sees their blocks in review.

## ADR-079 — The agent sets the course's subject itself, from the material

**Status:** accepted. Supersedes ADR-074's approval on `set_course_subject`.

**Context.** Asked to set up an AI-in-Games course created with the Python preset, the agent
asked the professor to approve "intro_python", the subject the course already had, and planned
the design against the Python style library before any subject was settled. Professors expect
the subject to be read off their syllabus, not chosen by them.

**Decision.** `set_course_subject` runs without an approval card. The agent decides the subject
from the material (a preset only when the course *is* that subject; otherwise custom), sets it
before the design so the design reuses the right library, and says in one line what it chose;
the professor corrects it in the chat. A call that asks for the subject and types the course
already has changes nothing and returns `changed: false`. The subject still can only change
before the course has questions or styles of its own, so an unapproved change cannot strand work.

**Consequences.** One fewer click in setup; a wrong guess is visible in the reply and fixed by
asking.

## ADR-080 — A question can carry a figure: diagram, chart or computed (PrairieLearn-style)

**Status:** accepted. Plan: `docs/FIGURE_QUESTIONS_MILESTONES.md` (fig1–fig6).

**Context.** Diagrams existed only in tutorials; question prompts drop images and raw html
(`frontend/src/components/prompt-text.tsx`), so the agent could promise a diagram question the app
could not make. Professors in CS, statistics and science courses ask about trees, processes, charts
and plots. A prototype (`/experiments/figure-questions`) showed the student side across subjects.

**Decision.**
1. A figure is an optional `figure` on any question's content, never a new question type; grading
   is unchanged. Kinds are defined once in `app/assessment/catalog.py` (`FIGURE_KINDS`) and nothing
   in the figure code names a subject: a course gets figures from its own material.
2. Three kinds: `diagram` (Mermaid source), `chart` (Chart.js spec with axis titles and x/y points),
   `computed` (an SVG drawn by a program that also computes the answer).
3. Computed figures are made at generation time, never while a student waits: the LLM writes a
   `generate(seed)` program, the configured executor runs it for K seeds (K=3) under a short timeout
   and output cap, each copy is validated by the question type's own draft model, and an attempt is
   served one copy chosen by its seed and scored against that copy's key. Programs that run long are
   rejected, not waited for.
4. A computed SVG is stored as a file under a configured directory and the database stores a pointer
   to it, never the SVG text: rows stay small and storage can move to object storage later.
5. A style says whether it uses a figure (`figure: none | diagram | chart | computed`), chosen by the
   drafter from the material.
6. Every figure has a required text alternative (`alt`): screen readers read it, and it is the only
   view of a computed figure the text-only judges and blind solver get.
7. A computed SVG is shown only through `<img>`, never inlined, so a script inside it cannot run;
   Mermaid keeps `securityLevel: "strict"`.

**Consequences.** Figure questions flow through the same dedup, solver and judge gates as text
questions, which now read the figure as text. Judges still cannot see pictures; a vision-model
judge is the follow-up if the cross-subject eval shows misdrawn figures passing. Figures from the
course book and answers given by drawing on a figure stay out of scope.

---

## ADR-081 — Approving a course design saves styles and starts the first questions

**Status:** accepted. Supersedes ADR-078's "new styles are drafted but not saved" and the follow-up
`save_style` / `plan_generation` / `run_generation` loop after design approval.

**Context.** After Approve design, the chat asked the professor to review each new style's
examples again and to price a generation run, while Course setup stayed on curriculum /
question types. The professor had already accepted those styles and recipes on the design card;
a second round of approvals and a long wait with no checklist movement felt like setup was not
done.

**Decision.** The design card's **Approve design** (or the professor saying so) is the only
gate. `approve_course_design` is not approval-gated: when the agent calls it, it runs at once —
drafts and saves each new question style (same checks as `save_style`), drafts and saves each
new recipe and approves them for the new curriculum (unchanged), imports the curriculum, and
builds a question setup from the design's per-subtopic style assignments with default cell
targets (no extra suggester call). Round 1 starts in the background only when imported
material clears a character threshold (`MIN_MATERIAL_CHARS`): a short syllabus alone is not
enough. The result's `material` reports counts and, when not ready, a `need` line the agent
must tell the professor, asking them to upload a textbook, slides or lecture video; generation
is then started later with priced `plan_generation` / `run_generation`. Failed drafts are
reported with `problem` and skipped; the rest of the design is saved. No second Approve/Reject
card, and no `save_style` loop for that design. Course setup then shows curriculum, question
types and tutorials done; review waits on material and the first questions.

**Consequences.** Design approval may spend generation credit without a separate spending card
when material is already rich enough. Default cell targets replace a per-approve
`suggest_setup` call. Style example cards no longer appear after a design approve.

---

## ADR-082 — The course assistant can search the open web

**Status:** accepted.

**Context.** After a design is approved, questions wait on enough imported material. Professors
often have only a syllabus and ask the assistant to find readings. The agent could invent URLs
or tell them to leave the chat.

**Decision.** `search_web` is an ungated agent tool (`app/web_search.py`) that queries DuckDuckGo
HTML over ``httpx`` and returns titles, URLs and snippets. It does not import pages into the
course: the professor still attaches a file or uses `import_material` for YouTube. The agent
instructions tell it to offer a search when material is short, and never to invent links.

**Consequences.** Search quality depends on DuckDuckGo's HTML; a provider API can replace the
backend later behind the same tool. No API key is required for local use.

## ADR-083 — Tutorial recipes are chosen by guidance level and outcome weight; `fits` is removed

**Status:** accepted.

**Context.** A recipe carried `fits` (a `ContentKind` list: code, concept, process,
misconception), and the composer and the live planner ranked recipes by how early their `fits`
came in a hand-written kind order (`app/tutorials/serving.py`: concept first before a topic,
code first after a code question). The order was a Python-specific guess, written once in
code, that does not carry to other courses and subjects, and it outranked the outcome weights
the system actually measures (Task 28).

**Decision.** Recipe selection is: student mastery -> guidance level (`guidance_for`) -> the
recipes whose `guidance_levels` include that level -> heaviest outcome weight first
(`ComposeState.weights`; missing is 1.0, 0 is never chosen) -> the seeded random tiebreak. The
live planner picks the heaviest-weighted candidate, then the lowest id. `ContentKind`,
`TutorialRecipe.fits`, `fit_rank` and `ComposeState.content_kinds` are deleted; the recipe
builder's drafting prompt now tells the model that the level is what gates a recipe, so it
lists only the levels the recipe can genuinely be written at, says in its prompt what the block
looks like at each, and lists cue only when the recipe makes sense at cue size (two sentences or
a three-element diagram; no table, list or code). Because the level now gates selection, the
block writer must honour it: the level is the last line of the writer's prompt and overrides
the recipe's shape (`app/tutorials/generator.py`). Before this, a table recipe written at cue
came back as the full worked table.

**Consequences.** No content-kind ranking anywhere; a new course gets no built-in format
preference until outcomes accumulate, so early choices are spread by the seed. Older recipe
YAML (files or course recipes stored in the database) that still has `fits:` keeps loading:
`TutorialRecipe` ignores unknown keys. The "Teaches well" row is gone from the recipe views.

## ADR-084 — Static quizzes are a separate, non-adaptive student link

**Context.** RQ1 compares no quizzes, non-adaptive quizzes and adaptive quizzes. The app had only
the adaptive classroom: questions selected per student, tutorials between them, mastery tracked.
The non-adaptive arm needs fixed questions on the same approved syllabus, the same for every
student, with fixed feedback and no tutorials, and the professor wants the course assistant to
write them.

**Decision.** A quiz (`quizzes`, `quiz_questions`, migration 0036) belongs to a course and one
approved curriculum version; each question is single-answer multiple choice under one subtopic,
with Markdown `prompt` and `explanation` (the static feedback). It is `draft` or `published`.
All operations are one service function each in `app/quizzes/service.py`, used by the professor
routes (`/api/quizzes`), the anonymous student routes (`/api/student-quizzes`) and the agent.
The assistant writes the questions itself from the syllabus and `search_material`
(`list_quizzes`, `create_quiz`, `add_quiz_questions`); drafts save without an approval card
because students never see them, and `publish_quiz` waits for approval. Students open
`/students/quiz/{courseId}`, pick a published quiz, see its topics and subtopics, and press
Learn on a subtopic to answer its questions in order. Answers are marked server-side, so the key
is never sent before a student answers. Nothing touches the adaptive engine, question bank,
review queue or classroom link.

**Consequences.** Quiz attempts are not stored on the server: the student link is anonymous,
so it cannot yet report per-student quiz results for the study. The student's own progress
(per-subtopic scores, the average, Review and Retake) is kept in that browser's localStorage
(`frontend/src/app/students/quiz/quiz-progress.ts`) and is lost with it. Adding that means a learner
identity on the quiz link (the classroom's `resume_token` is the obvious reuse) and an attempts
table. Quiz questions are not judged or reviewed like bank questions; the professor edits them
on the Quizzes page. Text glued to a closing code fence is moved to its own line on save, since
the model writes that often and Markdown would otherwise render the question inside the code.

## ADR-085 — Learn one topic: focused adaptive runs of at most ten questions

**Context.** The adaptive classroom had one mode: walk the syllabus in topic order, weighting
subtopics by weakness. A student who wants to work on one topic could not choose it. Offering
subtopics to students was tried and rejected: a learner cannot judge which subtopic they need,
and choosing one removes the weakness weighting that makes the run adaptive.

**Decision.** Students only ever see topics. A training run may carry `focus_topic_id` and
`question_limit` (`training_sessions`, migration 0037). The classroom lobby lists the topics
(`GET /api/question-sets/{id}/syllabus`, public; mastery for the token's own learner) with
**Auto mode** (unchanged: no focus, no limit) and **Learn** on each topic. Learn starts a run
whose draws come only from that topic's subtopics, still chosen by the learner's weakness, at
the difficulty the topic's mastery calls for; live generation targets the same topic. The
question card names the topic, not the subtopic. `FOCUS_QUESTION_LIMIT` is 10: once the run
has served ten questions the next draw ends the run and answers `focus_completed` (409); the
route commits the end before replying. The learner can end the run at any time.

Static quizzes (ADR-084) follow the same rule on the student side: the quiz page lists topics,
and Learn on a topic asks every question of its subtopics together
(`GET /api/student-quizzes/{quiz}/topics/{topic}`). Questions are still written and edited per
subtopic on the professor side.

**Consequences.** Mastery and weakness updates are the same as in auto mode, so a focused run
moves the learner along the syllabus too. A topic with fewer than ten bank questions serves
repeats or live questions for the rest, as auto mode does when a cell runs dry. Quiz progress
in the browser moved to a new key (`quiz-progress:v2:`), keyed by topic. The end of an
auto-mode run on `CurriculumCompletedError` still is not committed (pre-existing; not changed).

## ADR-086 — Question blueprints: Stimulus × Response × Generation mode

**Context.** A question's shape was split across three places: `QuestionType` (nine fixed types,
each owning a draft model, grading and checks), `StyleFigure` (an optional figure bolted onto any
type, ADR-080) and an optional `answer_check` program whose failure could soft-pass. The
combinations were open-ended, so nothing guaranteed that a figure and an answer key agreed, and
new CS item forms (read a table, trace a program, select all that apply) each needed a new type.
The plan is `docs/QUESTION_BLUEPRINTS_PLAN.md`.

**Decision.** Every assessment item is one registered **blueprint**: a fixed, code-owned
composition of three orthogonal axes, plus deterministic cross-checks.

- **Stimulus** (`app/stimuli/`): what the student reads beside the prompt — `none`, `code`,
  `diagram` (Mermaid), `chart` (Chart.js data), `table` (rectangular) or `svg` (a stored file
  key). Each has a frozen model, a deterministic check, a plain-text form for dedup and the
  text-only judges (`stimulus_as_text`) and a student whitelist (`stimulus_student_view`). The
  Mermaid, chart and SVG-storage code moved here from `app/figures/`, which re-exports it.
- **Response** (`app/responses/`): how the student answers and is graded — `multiple_choice`,
  `multiple_select`, `true_false`, `short_text` (with a named normalizer), `numeric`, `equation`,
  `ordering` (`allow_indent` distinguishes step ordering from code puzzles) and `code_editor`.
  Each maps stored content to one existing `graders/` capability; no grader changed.
- **Generation mode**: `direct` (one structured call) or `programmatic` (a seeded program emits
  copies), independent of the stimulus.

`app/assessment/blueprints.py` holds the catalog (`BLUEPRINTS`, 30 entries) and composes each
blueprint's structured-output model with `pydantic.create_model`
(`TaxonomyClaim + prompt + typed stimulus + response fields + explanation`; no stimulus field for
`none`, nor for `svg` in direct mode). Execution blueprints declare cross-checks that run the code
stimulus on the shared executor: the traced output equals the key and no distractor, a debugging
starter fails a test, a completion starter has a blank and is not the reference. A crash or
mismatch is a hard failure; there is no `answer_check` escape hatch. A course style stays a thin
pedagogical layer on one `blueprint_id`. `plan_for_blueprint` grades a stored blueprint question.
`TaxonomyClaim` moved to `app/domain/drafts.py` so the registry does not import the generator.

Rules: stimuli, responses and blueprints name no subject or preset (tested), and
`app/stimuli`/`app/responses` import only the domain, grading plans, settings, each other and
`graders` (tested in `tests/test_boundaries.py`).

**Consequences.** Supersedes `QuestionType × StyleFigure` and the optional `answer_check`
(ADR-080's figure contract survives as the stimulus contract). Existing courses, questions and
styles are not migrated; the legacy path keeps working until later milestones switch
persistence, validation, generation, styles, the API and the frontend to `blueprint_id`
(`bp2`–`bp7`). An ordering response never publishes stored indents (the legacy Parsons view
did). Executor outages raise `ExecutorError` from a cross-check and must not be recorded as a
failing check.

## ADR-087 — Retire from-scratch coding questions

**Context.** The `coding` type (and its blueprint `code_writing`) asks the student to write a
program in an empty editor. The product keeps the code types that start from given code
(`code_completion`, `debugging`, Parsons, output prediction) and drops writing from a blank.

**Decision.** The setting `RETIRED_QUESTION_TYPES` (default `coding`; read by
`catalog.retired_types()`) is the one switch. A retired type is not
offerable (`is_offerable`), is dropped from every course's stored types
(`course_question_types`), and any blueprint whose stored type is retired is not offerable and is
dropped from a course's stored blueprints (`offerable_blueprints`, `is_retired`,
`profile_for`, quiz authoring). Serving skips it: the adaptive bank (`StudentBank`,
`is_servable`) and the student quiz views and marking (`quizzes.service._served`).

The `code_writing` blueprint is removed from the catalog (29 blueprints); `is_retired` treats
an unregistered stored blueprint id as retired, so courses that stored it drop it.

**Consequences.** On the dev database the existing coding questions (bank and quiz), their
styles and the stored `coding`/`code_writing` course settings were deleted by a one-off
script, after a backup (`data/adaptive_trainer.db.bak-before-coding-purge-*`). No Alembic data
migration: any other database keeps such rows, hidden from students. `RETIRED_QUESTION_TYPES=`
turns the legacy `coding` type back on (not the removed blueprint). The type's module, grader and tests are kept; the test suite runs with nothing
retired and `tests/test_retired_types.py` covers the retirement.

## ADR-088 — Difficulty is pitched at the subject's audience

**Context.** The difficulty levels (`difficulty_bands`), shared by the generator and the
difficulty judge, were relative only to "a student who has just studied the section". Neither
knew the course is for beginners, so professors rejected questions as too subtle for an intro
course (CPython binding models, rarely taught literals), and the hard-cell "make it harder"
step had no ceiling. The difficulty judge can only answer easy, medium or hard, so a question
too hard for beginners still passes a hard cell.

**Decision.** A subject preset carries an `audience` (`SubjectPreset.audience`, copied onto
`SubjectProfile.audience`). Intro Python's is "first-year university students learning
Python, most of them programming for the first time"; other presets and custom subjects have
none and keep their prompts byte-for-byte. When set, `difficulty_bands` adds a paragraph that
pitches every level at that audience, caps hard at what such a student finishes in a few
minutes, and rules out corner cases, unexplained internals and later-section ideas. The
generator and the difficulty judge both read it. `_harden_follow_up` tells the model to make
the question hard as those levels define it, for that student.

**Consequences.** `RUBRIC_VERSION` is `question-metrics@3`: the Python judge panel changed, so
calibration and earned trust do not pool with `@2` (ADR-035 fingerprinting); every other
subject's panel name changes with the base version too. The audience is per subject, not per
course: an `intro_python` course for advanced students gets the same pitch until a course-level
field is added. A question beyond hard for the audience is still discouraged only through the
prompts; the judge has no verdict for it.

## ADR-089 — Live questions draw their book chunk least-recently-used

**Context.** A live question (`app.generation.live`) was grounded in `_chunk_for`'s top-1
retrieval hit for its subtopic. That query depends only on the subtopic, so once a student
had used up a cell's bank, every live question for that subtopic came from the same passage,
however many other chunks taught it.

**Decision.** `_live_chunk_for` takes the subtopic's top `LIVE_CHUNK_TOP_K` (5) hits at or
above `MIN_CHUNK_SCORE` and draws one with weight `score * exp(-LIVE_CHUNK_REUSE_DECAY * uses)`
(decay 1.0). `uses` counts how often each chunk grounded a question this student was served
for this subtopic (`student_attempts` joined to the questions' `spec.source_chunk_ids`), plus
this session's finished-but-unserved live jobs, so a prefetch does not reuse the passage of
the question still waiting. The draw is seeded `Random(f"{rng_seed}:chunk:{job.id}")`. With
no hit above the floor it falls back to the subtopic's evidence chunk, as before. Round
generation (`_chunk_for` with facets) is unchanged.

**Consequences.** Live questions vary their source passage per student; which chunk was used
is recorded in each question's frozen spec, and the weights are logged, not stored. The
sampling is soft: a chunk already used can be drawn again, at lower probability. For the RQ1
study, the adaptive arm's live questions now spread across passages; the non-adaptive arms
never generate live and are unaffected.

## ADR-090 — Study participants have accounts; the arm is drawn at signup

**Context.** The RQ1 study page (`/students/study/{courseId}`) kept the participant id, the
randomly drawn practice arm and step completion in the browser only (ADR-084's anonymous
links). A cleared browser or a second device made a new participant with a re-randomised arm,
and nothing on the server said who a participant was.

**Decision.** A participant signs up per course with a username, email and password
(`POST /api/study/{course_id}/signup`) and logs in later with the username or the email plus the
password. Accounts are `study_participants`, separate from professor `users`, so a participant
login can never reach the Studio. Username and email are lowercased and unique per course;
passwords are hashed with fastapi-users' `PasswordHelper` (argon2). The practice arm is drawn
uniformly (`secrets`) at signup and stored. A login is a random token in an HTTP-only `atstudy`
cookie, lasting 7 days. Only its SHA-256 is stored (`study_sessions`), and logout deletes it.
Step completion (`consent`, `demographics`, `pretest`, `practice`, `posttest`, `survey`) lives
on the account.
Quiz steps still finish in the browser (the quiz link stays anonymous) and the study page
records them on the account. The adaptive arm's classroom learner is enrolled by the backend
(`POST …/learner`) as `username (P-XXXXXXXX)` with the participant's email. A browser that
sees a different participant than last time, and every logout, clears the study's quiz
answers and the classroom identity it holds.

**Consequences.** Arm and progress follow the participant across devices. There is no password
reset or email verification for participants yet, and quiz answers are still not stored per
participant on the server (only the step's completion is).
`POST …/debug/switch-arm` exists in development only.

## ADR-091 — Study quiz answers are recorded per participant; research exports are pseudonymised

**Context.** The quiz link (ADR-084) grades answers without storing them, so the pre-test,
post-test and static-practice answers of study participants (ADR-090) existed only in their
browsers. RQ1's outcome measure and the static arm's practice could not be analysed.

**Decision.** The quiz answer request carries an optional `study_phase` (`pretest`, `posttest`,
`practice`), which the frontend sets from the course's study config for the study's own quizzes.
With a phase, the answer needs a valid `atstudy` login for the quiz's course (401 otherwise,
checked before marking) and is stored in `study_responses`: one row per participant and question, with the mark, the answer
text and copies of the quiz title, question type and subtopic. Each study question is answered
once: study quizzes offer no retake or retry, and a second answer is not stored; the endpoint
returns the first answer's mark with `already_answered` and `recorded_answer`. Without a phase nothing changes: the
quiz link stays anonymous and stateless. The study's quiz pages show a log-in prompt to a
logged-out visitor. Step completion stores the first completion time instead of `true`.
Three instructor-only CSV exports (`/api/courses/{id}/study/{participants,responses,
adaptive-practice}.csv`, course owner only) are keyed by participant code and never contain a
username or email; the adaptive arm's practice comes from the classroom's own
`student_attempts`.

**Consequences.** All three practice/test phases are analysable per participant, one answer per
question. The phase is supplied by the client, which only lets a participant mislabel their own
answers. Times are UTC. Withdrawal is a researcher action on request; the dashboard's
delete button is a placeholder for now. Retention (3 years) is a procedure, not automated; see
`docs/study-data.md`. A `demographics` step (Qualtrics, `NEXT_PUBLIC_STUDY_DEMOGRAPHICS_URL`)
follows consent.

## ADR-092 — The study arm follows sign-up order; the post-test opens when the researcher publishes it

**Context.** ADR-090 drew the practice arm at random at signup. The IRB protocol and consent form
for study 2501525-1 describe assignment by sign-up order instead, and the protocol's 14-day
practice period and 7-day post-test window were not enforced anywhere in the app.

**Decision.** Supersedes ADR-090's arm draw. `arm_for_signup` numbers a course's participants in
sign-up order: odd-numbered participants (1st, 3rd, ...) get the non-adaptive (`static`) arm,
even-numbered ones the `adaptive` arm, so the groups stay balanced. The post-test's timing is a
researcher action, not a timer: the post-test quiz stays unpublished during the practice
period, the researcher publishes it to open it and unpublishes it to close it. The study page
asks whether the post-test quiz is published and, while it is not, shows the step as not open
yet instead of a link.

**Consequences.** Assignment is predictable from sign-up order (as the protocol states).
Participants deleted on withdrawal still count toward the order only while their row exists, so
a deletion can shift later participants' parity; arms already stored never change. All
participants get the post-test window at the same calendar time, so practice length varies with
when each person signed up. `POST …/debug/switch-arm` still flips the arm in development.

## ADR-093 — Quiz questions carry a difficulty; a levelled quiz is answered at a chosen level

**Context.** The static Practice Quiz (quiz 9, the study's non-adaptive arm) had no difficulty on
its questions; "from easier to harder" was only the order they were written in. Students should
pick Easy, Medium or Hard for the whole quiz and switch any single question to another level.

**Decision.** `quiz_questions.difficulty` (migration 0044) holds `easy`/`medium`/`hard` as
`difficulty_bands` defines them; it is optional, so the pre-test, post-test and other quizzes stay
unlevelled and unchanged. A quiz is *levelled* when any of its questions has a difficulty.
`student_topic` then also returns `slots`: per subtopic, slot `k` holds the `k`-th question of
each level, so every question sits in exactly one slot. On the student page, Learn on a topic
opens a dialog with one card per level (question count, this browser's progress and score, and
Start, Continue or Review); the chosen level goes in the URL (`?level=`) and the run asks that
level's questions only. Questions carry no level switch. Progress is kept in the browser per
level (`quiz-progress:v3:{quiz}:{level}`), so each level is its own run. A Difficulty control on
the quiz page is "Ask each time" (the default: Learn opens the dialog) or one fixed level, with
which Learn goes straight to that level; auto mode runs at the fixed level, else the last one
chosen. A study answer copies the
question's difficulty into `study_responses.difficulty` and the responses CSV.

Quiz 9's 209 questions were labelled by hand against the bands, and 93 questions were written to
give every subtopic at least two per level (302 in all; `scripts/fill_quiz_difficulty.py`, which
runs every program and test before saving). No LLM judge was used for either.

**Consequences.** In the study, the static arm now chooses its own level, while the adaptive arm's
level follows mastery: learner control is a difference between the arms, and the recorded
difficulty is what makes it analysable. The labels are one rater's judgement and were not checked
by the difficulty judge. A professor sees levels only through the API for now; the Quizzes edit
page does not yet show or set them.

## ADR-094 — Auto mode reaches hard questions before a topic retires

**Context.** `TOPIC_ADVANCE_CEILING` was 0.60 (ADR-047) while HARD starts at
`MEDIUM_MASTERY_CEILING` = 0.85. A student answering every question right goes 0.10 → 0.28 → 0.57
→ 0.81, so auto mode retired the topic after easy, easy, medium and never served a hard question.
A focused run (ADR-085) has no ceiling, so it did reach hard: the two modes disagreed on when a
topic is learned.

**Decision.** `TOPIC_ADVANCE_CEILING` = 0.95. With the default BKT parameters a correct answer
from just under 0.85 lands at about 0.949, so only a correct answer given in the HARD band
crosses 0.95: a topic retires only after the student answers a hard question right. A perfect
student now sees easy, easy, medium, medium, hard (five questions) per topic.

**Consequences.** Auto mode spends more questions per topic, and a wrong answer at high mastery
keeps the student on the topic longer. The 0.60 tuning in docs/ADAPTIVE_TUNING_README.md no
longer describes the shipped value. The equivalence "0.95 = a correct hard answer" depends on
`p_slip`/`p_guess`/`p_learn`; changing them means re-checking it.

## ADR-095 — BKT slip is 0.15

**Context.** `p_slip` was 0.05 (ADR-041 defaults, kept by the tuning in
docs/ADAPTIVE_TUNING_README.md). It says a student who knows a topic answers wrong only 5% of the
time, so one wrong answer was read as near-proof they never knew it: mastery fell from 0.57 to
0.11, back to the starting easy questions.

**Decision.** `p_slip` = 0.15. A miss at 0.57 now lands at 0.24, at 0.81 at 0.49 (still medium),
at 0.93 at 0.75. A perfect student still goes 0.26 → 0.52 → 0.76 → 0.90 → 0.96: easy, easy,
medium, medium, hard, five questions per topic. A correct answer from just under 0.85 reaches
0.943, so ADR-094's "only a correct hard answer crosses 0.95" still holds; a test pins it.

**Consequences.** Mastery moves less on every answer, right or wrong. The tuning history for the
old value is unchanged and no longer describes the shipped default.

## ADR-096 — Subtopic weakness starts at 0.5, so a wrong answer raises it

**Context.** Every subtopic's weakness started at 1.0, which was also its maximum (ADR-041). A
wrong answer could not lift a subtopic above ones the student had never seen; weakness only fell
after right answers. With five or so questions per topic, the roulette was close to a uniform
draw, and a missed subtopic was no more likely to come back than an untouched one.

**Decision.** `INITIAL_SUBTOPIC_WEAKNESS` = 0.5; the cap is a separate
`MAX_SUBTOPIC_WEAKNESS` = 1.0; the floor stays 0.05 and the rate 0.25. A miss on an untouched
subtopic takes it to 0.625 and a right answer to 0.375, so among six untouched subtopics the
missed one is drawn next 1.25 times as often as each of the others (two misses: 0.72, 1.44×).

**Consequences.** Weakness now pulls the draw toward mistakes as well as away from right
answers. Stored weaknesses from before keep their values; untouched subtopics read 0.5. No
migration: the column has no database default.

## ADR-097 — A missed subtopic is served one level easier

**Context.** Difficulty came only from the topic's BKT mastery, so every subtopic of a topic got
the same level: a student strong in `if` but who missed `elif` got medium `elif` questions, and
a miss on `elif` pulled `if` down too. Taking difficulty from subtopic weakness alone was
simulated and rejected: with ~5 questions spread over a topic's subtopics, a student answering
everything right saw a hard question in only 12–47% of topics, breaking ADR-094.

**Decision.** `difficulty_for(mastery, weakness)` (`app/adaptive/selection.py`): the topic's
BKT band sets the level; if the drawn subtopic's weakness is above `INITIAL_SUBTOPIC_WEAKNESS`
(0.5, ADR-096) — the student has missed it — the request is one level easier (hard → medium,
medium → easy). Weakness never raises the level. Used by bank draws and live generation alike.

**Consequences.** A student who answers everything right is unaffected and still ends each topic
on a hard question. The lowered level is what is recorded as `requested_difficulty`. The
students API's per-topic `next_difficulty` still shows the topic band only.

## ADR-098 — An answer is weighed by its question's difficulty

**Context.** `update_mastery` used one slip and guess for every question, so a right answer to an
easy question raised mastery exactly as much as a right answer to a hard one, and a miss on a
hard question cost as much as a miss on an easy one. With ADR-097 serving missed subtopics one
level easier, the easier answers still counted at full weight.

**Decision.** BKT slip and guess depend on the answered question's difficulty
(`BKT_PARAMETERS_BY_DIFFICULTY`, `app/domain/mastery.py`): easy slip 0.10 / guess 0.35, medium
0.15 / 0.30 (the default, ADR-095), hard 0.25 / 0.20. `submit_answer` uses the question's own
difficulty. At mastery 0.52 a right answer gives 0.74 (easy), 0.76 (medium), 0.81 (hard); a
wrong one 0.17, 0.21, 0.28.

**Consequences.** A student answering everything right still sees easy, easy, medium, medium,
hard (0.25 → 0.47 → 0.73 → 0.89 → 0.97). A right easy or medium answer from below the hard band
cannot reach 0.95 (at most 0.938 / 0.943), so ADR-094 still holds; a test pins both. Guess is
not yet set per question format (a true/false guess is 0.5).

## ADR-099 — The guess rate comes from the question's format; only the hard band finishes a topic

**Context.** BKT's guess was 0.35 / 0.30 / 0.20 by difficulty (ADR-098) for every format, so a
lucky true/false answer counted as much as a program that passed its tests. ADR-094's "only a
correct hard answer crosses 0.95" also held only because guess was at least ~0.26: with a low
guess, one right medium answer at 0.84 jumps past the ceiling.

**Decision.**
- `chance_of_guessing` (`app/adaptive/scoring.py`) gives the format's blind-guess rate: true/false
  0.5, one-answer multiple choice 1 / its options, multiple select and every written answer
  (code, output prediction, Parsons, numeric, equation, short text) 0. From the blueprint's
  response when there is one, else the legacy question type; unknown formats keep ADR-098's guess.
- `bkt_parameters_for(difficulty, chance)`: guess = max(min(chance, 0.5), written-answer floor),
  floor 0.15 / 0.10 / 0.05 for easy / medium / hard. Slip stays by difficulty (ADR-098).
- `hold_short_of_ceiling`: an answer given while mastery is below the hard band (0.85) leaves
  mastery at most `TOPIC_ADVANCE_CEILING − 0.01`. ADR-094's rule is now explicit, not a side
  effect of the numbers.

Simulated, one topic, 4000 runs (old = uniform 0.3 guess):

| Format | Student | Old: finish, questions | New: finish, questions |
|---|---|---|---|
| true/false | knows it | 100%, 5 | 100%, 9 |
| true/false | guessing | 44%, 17 | 4%, 21 |
| multiple choice (4) | knows it | 100%, 5 | 100%, 5 |
| multiple choice (4) | guessing | 1% | 3% |
| written | knows it | 100%, 5 | 100%, 4 |
| written | right ~70% | 96%, 12 | 100%, 8 |

**Consequences.** True/false-heavy topics take longer; a student right 70% of the time on
true/false finishes only 58% of topics within 30 questions, since that is weak evidence against a
50% coin. Mastery from a written answer moves fastest. In the hard band a missed subtopic is
still served medium (ADR-097), and a right answer to it can finish the topic.

## ADR-100 — Live questions skip the AI judges and are checked for duplicates instead

**Context.** A live question took ~17 s, ~6.4 s of it two sequential judge calls (subtopic,
difficulty); hard questions added a generatability call. Live generation never ran the bank's
duplicate check (`DuplicateChecker`): its only guard was three existing questions shown in the
prompt.

**Decision.** `LIVE_JUDGES = False` (`app/generation/live.py`).
- `generate_round_question(..., judges=False)`: `RoundReview` gets no judge; no subtopic,
  difficulty or issues judge runs, and a `SKIPPED` evaluation is stored. The hard-question
  generatability check is skipped too. The deterministic checks (answer key, code run,
  target-subtopic claim) and the professor's custom rules still run.
- Live generation now passes `DuplicateChecker`: the draft is embedded and compared with the
  topic's approved, hidden and validation-passed questions (cosine ≥ 0.90, or an exact match).
  A duplicate is retried with the existing questions it resembles given back **in full** (up
  to three), and an instruction to generate a new question that asks something different.
  This retry text is now used by round generation too.
- An unjudged question is always routed `pending` (never auto-approved); it is still servable to
  the student it was made for, as before.

**Consequences.** About 6 s faster per live question (more for hard). Nothing checks that a live
question assesses its target subtopic or level: the topic judge caused 9 of 10 live retries, so
roughly that share of live questions may test a neighbouring subtopic until the professor reviews
them. A duplicate still present on the last attempt is kept, flagged and held, as in rounds.
Setting `LIVE_JUDGES = True` restores the judges.

## ADR-101 — A course sets its question-type mix with a slider per type

**Context.** Which style a generated question uses was an equal draw among the styles a cell
allows, lowered only by professor rejects (`style_weights`). A professor who wanted more code
completion than multiple choice could only switch types off, which is all or nothing.

**Decision.** `courses.question_type_weights_json` (migration 0045) holds a slider position per
question type, 1 (fewer) to 5 (more); a type without one sits at 3, and only off-middle values
are stored. `mix_weights` (`app/generation/rounds.py`) multiplies the reject-adjusted style
weights by the type's slider value, divided by the number of that type's drawable styles in the
cell, so a type is not drawn more often just because it has more styles. Round planning
(`plan_targets`) and live generation (`plan_target`) both apply it, reading the course row at
draw time. It is set with `PATCH /api/courses/{id}` (`question_type_weights`, a full
replacement) from a "Weight in the mix" slider in the question setup dialog's type panel,
shown in the whole-course scope only. It saves on release and does not save the setup, so it
never starts a generation round.

**Consequences.** A change steers only questions generated after it; questions already written,
approved or served are untouched, and no history of past mixes is kept. The mix is per course,
not per subtopic. It is a draw weight, not a quota: a cell can only draw styles that can write
its difficulty (in Intro Python almost every hard cell is code completion), so the percentage the
dialog shows is the type's share of the slider total, not a guaranteed share of the bank. It
weighs styles in the draw only; adaptive selection from the existing bank is unchanged.

## ADR-102 — The study has no debug switches; steps always unlock in order

**Context.** ADR-090 and ADR-092 left `POST /api/study/{course_id}/debug/switch-arm`, which let a
participant flip their own practice arm whenever `ENVIRONMENT` was `development` (the default),
and the study page had `ENFORCE_STEP_ORDER = false`, which opened every step at once. Either one,
left on in a real run, lets a participant change their condition or skip the pre-test.

**Decision.** Both are removed. A participant's arm is set only at signup, and a step unlocks only
once every step before it is done.

**Consequences.** Testing the other arm's flow means signing up a second participant (arms
alternate by signup order). Testing a later step means completing or confirming the earlier
ones first.

## ADR-103 — Study participants reset a forgotten password by email; expired logins are purged

**Context.** A participant who forgot their password lost their progress and arm: the study had
no reset (ADR-090). Expired `study_sessions` rows were refused when used but never deleted.

**Decision.** `POST /api/study/{course_id}/password/forgot` answers 202 whether or not the email
has an account here, and if it has, emails a link to
`/students/study/{course_id}/reset-password?token=…` through the professor accounts' sender
(`app/auth/email.py`, `EMAIL_BACKEND`). The token is random; only its SHA-256 is stored, in
`study_password_resets` (migration 0046), for one hour; a newer request replaces it.
`POST …/password/reset` sets the new password, deletes the link and every existing login of that
participant, and logs this browser in. Expired logins and links are deleted whenever a login or a
reset link is created, not by a scheduled job.

**Consequences.** Reset needs a working `EMAIL_BACKEND=smtp` in a real run; with `console` the link
is only in the backend log. Arm and progress are untouched by a reset. There is still no rate limit
on login, signup or forgot-password.

## ADR-104 — A development-only Skip on the study's quiz steps

**Context.** ADR-102 removed the study's debug switches. Testing the later steps still meant
answering a whole pre-test, practice set and post-test.

**Decision.** The study page shows a Skip button on Pre-test, Practice and Post-test only when
`process.env.NODE_ENV === "development"` (`next dev`); it marks the step done through the existing
`PUT …/steps/{step}`. A production build inlines `NODE_ENV=production`, so participants never see it.

**Consequences.** No backend change and no new route. A skipped quiz step has no answers recorded,
so a skipped test participant's rows in the research export are incomplete; delete test accounts
before a real run.

## ADR-105 — Header authentication behind the UNR Keycloak gateway

**Status:** accepted. In `AUTH_MODE=header` it supersedes ADR-061's public registration, cookie
logins and email verification, ADR-090's participant signup, login and `atstudy` cookie, and
ADR-041's "students never log in" (a student now has a gateway identity, though still no
`UserRow`). `AUTH_MODE=password` (the default, local development) keeps all three unchanged.

**Context.** Production sits behind UNR's SSO gateway (Keycloak via mod_auth_openidc),
which authenticates every request and forwards `X-Auth-User-Id` (the Keycloak
UUID), `X-Auth-Email` (`NetID@unr.edu`), `X-Auth-Name` and `X-Auth-Groups`. A second set of
app passwords would duplicate that login and its account lifecycle.

**Decision.** In header mode identity comes only from those headers, per request; the app keeps
no session and reads no cookie. A missing or invalid UUID or email is 401. `X-Auth-Name` is UTF-8
that Starlette decodes as Latin-1, so it is re-decoded (raw value on failure); `X-Auth-Groups` is
ignored. Roles are decided in the app: a professor is a `UserRow` granted by
`python -m app.auth.grant_professor` (by email, linked to the Keycloak id on the first login with
that email, once; or by attaching an id to an existing account). Headers never create or promote
a `UserRow`; anyone else is a student, and professor routes answer 403 `not_professor`. The one
`current_active_user` dependency switches on the mode, so every professor route follows. A
student is a per-course study participant keyed by `(course_id, external_id)` (migration 0047),
created by `POST /api/study/{course_id}/join` with the same arm alternation and code as a signup
(ADR-092) and an unusable random password; a password-mode participant with the same email is
linked, not duplicated. The password routes (professor and study) are 404 in header mode;
`GET /api/auth/mode` tells the frontend which mode it is in. Caddy strips `X-Auth-*` unless the
TCP peer (`remote_ip`, not `client_ip`) is `GATEWAY_IP` (set in `.env`), the address the gateway
connects from.

**Consequences.** The trust boundary is Caddy's peer-IP check: if the gateway's egress address
changes, header logins stop (headers stripped) rather than open up; the address still needs
confirming with the gateway's admin (Zach). The backend port must not be reachable except
through Caddy. Logout goes to `GATEWAY_LOGOUT_URL`, unset for now. TODO(real): gateway logout
fails with Keycloak 400 "missing id_token_hint"; the logout buttons stay hidden until it works.

## ADR-106 — The server guards study quizzes and student spend

**Status:** accepted. Amends ADR-084 (the quiz link is anonymous), ADR-091 (the page says which
study step an answer belongs to), and ADR-041/ADR-060 (students are anonymous token holders).

**Context.** A security audit found that anyone who could reach the server could read the pre-test
and post-test, get their answer key by leaving `study_phase` out of the request, enrol invented
learners, and start paid live questions. In header mode study answers were also refused, because
the answer route still read the `atstudy` cookie.

**Decision.** `app/study/quizzes.py` says which quizzes are study steps. Their questions are
served, marked and run only for a participant (gateway id or `atstudy` cookie, by mode) who has
finished the earlier steps, and every answer is recorded; the request no longer carries the step.
Pre-test and post-test answers are marked and stored, but the response carries no mark, feedback or
answer key, so participants cannot pass answers on; static practice keeps its feedback.
In header mode every student route needs the gateway identity. A classroom learner carries that
user's `external_id` (migration 0048): enrolling again returns the same learner, and a resume token
works only for its owner. Live questions are capped per student and per course over 24 hours, and
code runs plus submitted answers per user per minute.

**Consequences.** Password mode stays anonymous outside study quizzes, for local development. The
quiz ids live in two places, `app/study/quizzes.py` and `study-config.ts`; a test compares them.
Steps are still self-reported, so the order check stops early viewing by link, not a participant
who calls the API to mark steps done.
The run limit is per backend process (production runs one).
