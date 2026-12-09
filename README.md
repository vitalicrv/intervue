# Intervue

Personal interview-prep tool. Paste a job description and your profile; it finds the skills the job
needs, splits them into **gaps** (not on your profile) and **matched**, and generates a ~30-question
multiple-choice quiz (default 70% gaps / 30% matched) with a teaching note per question. Quizzes,
answers and flags are saved so you can come back over several days and retake what you missed.

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node 24
- An Anthropic API key

## Setup

```powershell
Copy-Item backend/.env.example backend/.env   # then set ANTHROPIC_API_KEY in backend/.env
cd frontend; npm install
```

## Run

Backend (from the repo root):

```powershell
uv run --directory backend --env-file .env uvicorn app.main:app --port 8000
```

Frontend (second terminal):

```powershell
npm run dev --prefix frontend
```

Open http://localhost:5173. Data lives in `backend/intervue.db` (SQLite, git-ignored).

## Getting your data in

LinkedIn can't be read automatically. Copy the job posting text into the job box. For your profile,
paste the text or use LinkedIn's **More → Save to PDF** on your own profile and upload that PDF.

## Tests

```powershell
uv run --directory backend pytest
npm run build --prefix frontend   # type-check
```

Tests never call the Claude API.

Every pull request into `main` runs the backend tests, frontend build and frontend lint
automatically (`.github/workflows/ci.yml`).

## Notes

- Model: `claude-sonnet-5-5` via the `anthropic` SDK's structured outputs, with server-side refusal
  fallbacks enabled. One call analyzes the job, one generates the quiz (about a minute).
- Design: `docs/superpowers/specs/2026-11-30-intervue-mvp-design.md`.
