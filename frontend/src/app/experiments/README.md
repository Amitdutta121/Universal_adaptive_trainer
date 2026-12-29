# `/experiments` — standalone design prototypes

Self-contained UI prototypes that are **not** part of the Instructor Studio and
**never** call the API or an LLM. `AppChrome` (`src/components/app-chrome.tsx`)
skips any path under `/experiments`, so each one renders with its own full-page
shell and no auth gate.

Use these to review and iterate on a design in isolation, then port the pieces
into the real app.

## Running one

The prototypes are plain routes in the existing app — no separate server.

```bash
cd frontend
pnpm dev
```

Then open the route directly. No login, no backend needed.

| Route | What it is |
| --- | --- |
| [`/experiments/student`](http://localhost:3000/experiments/student) | The student-facing adaptive practice flow: welcome → question → result → summary, with a progress panel. All questions, scoring and mastery numbers are mock data generated in the browser. |
| [`/experiments/tutorials`](http://localhost:3000/experiments/tutorials) | The student-facing tutorial reader: course outline, a tutorial with runnable-looking code, callouts, self-checks and source notes. Content, outputs and book pages are hand-written mock data. |
| [`/experiments/tutorials-cards`](http://localhost:3000/experiments/tutorials-cards) | Tutorial variant A: one idea per card, about 8 cards, keyboard paging, a one-question check at the end. |
| [`/experiments/tutorials-trace`](http://localhost:3000/experiments/tutorials-trace) | Tutorial variant B: step through a loop line by line with live variables, then predict a result. |
| [`/experiments/tutorials-inline`](http://localhost:3000/experiments/tutorials-inline) | Tutorial variant C: no tutorial page; a wrong answer opens a short refresher drawer aimed at the misconception picked. |
| [`/experiments/tutorials-sheet`](http://localhost:3000/experiments/tutorials-sheet) | Tutorial variant D: a one-screen cheat sheet with an interactive number line for `range()`. |
| [`/experiments/tutorials-predict`](http://localhost:3000/experiments/tutorials-predict) | Tutorial variant E: predict what the code prints, see the real result, one line of insight. |
| [`/experiments/login`](http://localhost:3000/experiments/login) | Four versions of the sign-in page (`?v=a` … `?v=d`): split with a product screenshot, instructor/student side by side, remembered-account picker, quiet with SSO + email link. Mock sign-in only; password `wrong` shows the error state. |
| [`/experiments/tutorials-deck`](http://localhost:3000/experiments/tutorials-deck) | Final variant F: short decks for five topics (conditionals, while, functions, lists, recursion), each with a step-through simulator recorded from real Python, predict-first, and a faded completion. |
| [`/experiments/course-capabilities`](http://localhost:3000/experiments/course-capabilities) | The professor's course capabilities setup: pick a subject preset, enable grading capabilities, see which question types they allow. Four versions behind a switcher (`?v=a` guided setup, `?v=b` live matrix, `?v=c` settings table, `?v=d` pick question types). Registry and course state are mock data in `mock-capabilities.ts`. |
| [`/experiments/question-setup`](http://localhost:3000/experiments/question-setup) | The professor's question setup wizard after book import and taxonomy approval: mine the book, approve or skip suggested question styles (two examples each), review the chosen styles and the rules taken from skips, then a subtopic × difficulty plan. Three courses behind a switcher (`?d=python`, `physics`, `biology`). Mining output, styles and examples are mock data in `mock-*.ts`; the Python taxonomy and current counts are copied from the dev database. |
| [`/experiments/question-types`](http://localhost:3000/experiments/question-types) | Type-first question setup for a new Intro Python course (the only subject with a style library), as finalized: types for the whole course (all allowed, every style on), adjusting one subtopic (AI-attached styles, local overrides, Custom marker), the turn-off dialog (stop new / also hide existing from students), the turn-back-on dialog (show hidden questions again), targets, and course Settings (a blocked type is greyed in setup with "Allow"). Styles are generated from `styles/intro_python/*.yaml` (`library-python.ts`); AI fit, question counts and targets are stand-ins (`setup-model.ts`). Jump with `?screen=` or the bar on top (`[` / `]`). |
| [`/experiments/learning-charts`](http://localhost:3000/experiments/learning-charts) | Charts that can show a class is learning: a learning curve on a fixed cohort (with 95% intervals), first against latest answer per subtopic, and the learning curve split by difficulty. Points under 5 answers are drawn hollow. Two datasets: a simulated class that learns (`mock-learning.ts`) and a snapshot of CS189's answers (`cs189-snapshot.ts`). The analysis in `learning-analysis.ts` is pure and tested, ready to run on API rows. |
| [`/experiments/tutorials-practice`](http://localhost:3000/experiments/tutorials-practice) | Final variant G: practice-first across the same five topics; a wrong answer climbs a help ladder ending in an editable simulator backed by a small TypeScript Python interpreter checked against CPython. |
| [`/experiments/figure-questions`](http://localhost:3000/experiments/figure-questions) | Questions with figures on the student side, using the real answer widgets. Two tabs: CS 681 AI in Games (game tree, alpha-beta, behaviour tree, FSM, MCTS visits, a computed A* grid, and four text-only questions in `mock-ai-games.ts`) and other subjects: Mermaid diagrams (flowchart, automaton, class diagram), Chart.js charts (bar, line), and computed SVGs with a per-student variant switch. The computed SVGs and their keys are real output of a PrairieLearn-style `generate(seed)` matplotlib program run for three seeds; everything else is written in `mock-figure-questions.ts`. |
| [`/experiments/prompt-text`](http://localhost:3000/experiments/prompt-text) | `PromptText`, the shared renderer for question prompts (Markdown, code, lists, tables, KaTeX math), across seven subjects and eight question types, with a toggle against today's plain text and the clamped table preview. Two Python prompts are copied from the dev database; the rest are written in `mock-prompts.ts`. |
| [`/experiments/notebook-questions`](http://localhost:3000/experiments/notebook-questions) | A notebook question type worked in Google Colab: the generator drafts role-tagged cells (setup, given, task, self-check, hidden test); the professor reviews them with a reference/starter toggle; the student downloads a real nbformat 4 `.ipynb`, works in Colab and uploads it back. Six questions (pandas, NumPy, matplotlib, dicts, a debugging fix, a three-step regression). Building the notebook and finding task cells (by `# TASK n` line, then cell metadata) and Colab-only lines are real; grading is mocked in `notebook-model.ts`, but every reference, starter and wrong attempt in `mock-notebooks.ts` was run in Python against its tests. The footer submits sample notebooks to show each result state. |

## `/experiments/student` layout

```
student/
  page.tsx                server component: route + <title> metadata
  student-experience.tsx  client orchestrator: state machine, persistence, focus
  session-types.ts        the in-memory session shape
  mock-data.ts            stand-in question bank + selection / scoring / mastery
  components/
    welcome-panel.tsx     entry screen: name, practice-set picker, resume
    question-panel.tsx    the current question + answer widgets (per type)
    result-panel.tsx      score, feedback, mastery shift, answer key
    answer-review.tsx     "what was correct" for each question type
    progress-aside.tsx    topic mastery + focus areas
    summary-panel.tsx     end-of-session recap
```

### What is faked, and where the seam is

`mock-data.ts` is the only place with fake data. It provides deterministic
stand-ins for four things the real app gets from the API
(`src/app/students/join/session/[training_session_id]/student-session-screen.tsx`):

- `selectNextQuestion` — the weakness-weighted "what to serve next" pick.
- `scoreAnswer` — answer scoring, including partial credit.
- `applyOutcome` — the mastery / weakness shift each answer causes.
- `initialProgress` — a believable starting profile per practice set.

A seeded PRNG stands in for the randomness in the real selection roulette, so a
given session seed always produces the same run. To port the design, replace
`mock-data.ts` with the typed query layer and keep the components.

### State & persistence

The whole session lives in one reducer in `student-experience.tsx` and is
persisted to `localStorage` (`adaptive-trainer:experiment:student`) on every
change, so a reload resumes. The active set and phase are also mirrored into the
URL query string. "Reset prototype" (in the Prototype controls block, or "Start
over" on the summary) clears it, behind a confirm dialog.

### Prototype controls

At the bottom of the page: a checkbox to make the next answer submit fail once
(to preview the connection-drop recovery flow) and a reset button.
