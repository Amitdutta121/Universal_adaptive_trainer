<p align="center">
  <img src="docs/images/logo.svg" alt="Universal Adaptive Trainer logo" width="96">
</p>

<h1 align="center">Universal Adaptive Trainer</h1>

<p align="center">
  Build an adaptive course from your own material. AI drafts the curriculum, tutorials<br>
  and questions, learns your standards from your reviews, and adapts practice to each student.
</p>

<p align="center">
  <a href="#getting-started">Getting started</a> ·
  <a href="docs/SETUP.md">Setup</a> ·
  <a href="docs/DEPLOYMENT.md">Deployment</a> ·
  <a href="docs/LOCAL_DEVELOPMENT.md">Local development</a> ·
  <a href="../../issues">Issues</a>
</p>

<p align="center">
  <img src="docs/images/social-preview.png" alt="Universal Adaptive Trainer: build an adaptive course from your own material, shown beside the review queue" width="900">
</p>

Universal Adaptive Trainer is a self-hosted adaptive learning platform for professors and
instructors. It uses large language models (LLMs) to generate practice questions and tutorials
from your textbooks, lecture slides and videos. Every question is checked by automated graders
and LLM-as-a-judge evaluation before you review it. Students then practice in an adaptive
sequence driven by their mastery of each topic. It works with OpenAI, Anthropic, OpenRouter,
Azure OpenAI or a local model.

## Features

- Import books, PDFs, slides and YouTube lectures, and organize them into topics and subtopics.
- Generate questions from your own material: multiple choice, true/false, Parsons problems,
  code completion, coding, debugging, output prediction, numeric and equation answers.
- Check every question automatically. Code is run, numeric answers are compared with units,
  formulas are compared symbolically, and a panel of AI judges rates difficulty and topic fit.
- Review questions in one queue. Your accept and reject decisions teach the generator and the
  judges for the next round.
- Share a link with your class. Students sign in with a name and email, and each answer
  updates their mastery of that topic, which decides the next question.
- Live tutorials and a coverage view show which topics a question set teaches and tests.
- Works with intro Python, physics, machine learning and biology courses out of the box,
  or any subject you define.

### Adaptive rules

Each topic's mastery is a BKT probability from 0 to 1.

| Mastery | What the student gets |
|---|---|
| below 0.45 | easy questions |
| 0.45 up to 0.85 | medium questions |
| 0.85 or higher | hard questions |
| 0.95 or higher | topic is done; the student moves to the next topic (reached only by answering a hard question right) |

Set in [`app/domain/mastery.py`](app/domain/mastery.py) (`LOW_MASTERY_CEILING`,
`MEDIUM_MASTERY_CEILING`, `TOPIC_ADVANCE_CEILING`). How these were chosen:
[docs/ADAPTIVE_TUNING_README.md](docs/ADAPTIVE_TUNING_README.md).

<p align="center">
  <img src="docs/images/demo.webp" alt="Product tour recorded in the running app: uploading a book, the curriculum of topics and subtopics, creating a tutorial recipe that AI drafts and writes examples for from the book, the verified question bank, reviewing questions with AI judges, and a student getting live tutorials and adaptive questions as their mastery changes" width="900">
  <br>
  <sub><a href="docs/videos/demo.mp4">Watch the tour in full quality (MP4, 1 min 54 s)</a></sub>
</p>

## Getting started

The quickest way to run it is with Docker:

```bash
git clone https://github.com/Amitdutta121/Universal_adaptive_trainer.git
cd Universal_adaptive_trainer
docker compose up --build
```

Open [http://localhost:3000](http://localhost:3000) and sign in with `dev@local.test` /
`devpassword123`. This account exists only in development.

To run it without Docker, install the backend and the frontend once (see
[docs/SETUP.md](docs/SETUP.md)), then start each in its own terminal:

```bash
python -m app          # backend, from the activated .venv
cd frontend && pnpm dev   # frontend
```

[docs/SETUP.md](docs/SETUP.md) has step-by-step instructions for Windows, Linux, macOS and
Docker, the list of supported model providers (OpenRouter, OpenAI, Anthropic, Azure OpenAI,
xAI, DeepSeek, or any OpenAI-compatible server such as vLLM or Ollama), and how to run student
code in a sandbox before you open the app to a class.

To put it on a server for a class, follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): one Linux
machine, Docker, and automatic HTTPS.

## Development

```powershell
# backend tests and lint
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .

# frontend type check, lint and tests
cd frontend
pnpm tsc --noEmit
pnpm biome lint src
pnpm vitest run
```

Tests that call a real model are skipped by default because they cost money. Run them with
`pytest -m integration`.

Each LLM component (curriculum drafting, question generation, the judges, tutorials and the
course-setup agent) has its own eval against fixed cases; methods, latest results and the
failures they found are in [docs/EVALS.md](docs/EVALS.md).

## Built with

FastAPI, SQLAlchemy and Alembic on the backend; Next.js, React, TanStack Query and Tailwind on
the frontend. It uses SQLite locally and is written to run on PostgreSQL.

## License

No license has been chosen yet. PDF import uses PyMuPDF, which is licensed under AGPL-3.0.
