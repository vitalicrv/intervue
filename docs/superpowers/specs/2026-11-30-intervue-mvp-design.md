# Intervue MVP — Design

Date: 2026-11-30
Status: Draft, awaiting approval

## 1. Intent

A personal web app for preparing for technical interviews. You give it a job
description and your own profile. It works out which skills the job needs,
compares them with what your profile shows, and generates a short
multiple-choice quiz focused mostly on your gaps. It is a **learning tool**,
not only a test: every question carries a short teaching note, and you come back
to the same job over several days to work on your weak spots.

Built for one user (the author) first. Others may use it later, so nothing
should block that, but nothing for multiple users gets built now.

## 2. Goals

- Paste a job description and your profile, then get a quiz that takes 45–60 minutes.
- The quiz targets the job: mostly skills the job wants that are missing from your profile (gaps), plus some skills it wants that you do have (matched).
- Learn from it: immediate right/wrong feedback, the correct answer, and a teaching note.
- Keep everything, so you can come back over several days, review, and retake the questions you missed.

## 3. Non-goals (MVP)

- User accounts, login, multiple users.
- Reading LinkedIn automatically (scraping, URLs, LinkedIn API).
- Code-snippet questions ("what does this print?"). Concept questions only.
- Open-ended or free-text questions.
- Progress charts or analytics across sessions.
- Hosting or deployment. It runs locally.
- Mobile layout polish (it should be usable on desktop; mobile is not a target).

## 4. Anti-goals (what would make it a failure even if it works)

- **It teaches wrong things.** AI-written answer keys are sometimes wrong; a learning tool that confidently teaches a mistake is worse than none. Hence the "this question is wrong" flag (§7.5).
- **Getting data in is a chore.** If starting a session takes more than a minute or two of copy-paste, it won't get used.
- **The quiz drifts out of the 45–60 minute window** (too long to finish in one sitting, or trivially short).
- **Generic trivia.** Questions must be pitched at the job's seniority and about the skills that job names.

## 5. Constraints

- **LinkedIn is not read automatically.** Its terms forbid scraping, its pages need a login and block bots, and its official API doesn't expose job postings or other people's profiles. Input is by copy-paste and PDF upload (§7.1).
- **Single user, local.** Runs on the author's machine. No auth.
- **AI cost is paid by the author** via their own Anthropic API key, kept in a backend `.env` file (never sent to the browser, never committed).
- **Stack (decided):** Python backend API + React frontend (§8).

## 6. Approaches considered

| Approach | Trade-off | Outcome |
|---|---|---|
| TypeScript all the way (React + Node in one repo) | One language, shared types; not what the author wants to explore | Not chosen |
| ASP.NET Core API + React | Author's strongest stack; two toolchains, duplicated types | Not chosen |
| Python all the way (FastAPI + Jinja templates + htmx) | One language, fewest moving parts; less flexible UI | Not chosen |
| **Python API (FastAPI) + React frontend** | Two languages/toolchains; author wants to see a Python backend, and React keeps the UI flexible for later | **Chosen by the author** |

## 7. What it does

### 7.1 Start a prep session

One screen with two inputs:

- **Job description:** a text area. You paste the posting text from LinkedIn (or anywhere).
- **Your profile:** either paste text **or** upload a PDF. LinkedIn's "Save to PDF" button on your own profile produces a clean PDF. The PDF is sent straight to Claude, which reads PDFs natively, so there's no PDF-parsing library.
  - *Builder's call (proposed):* remember the most recent profile and pre-fill it next time, since your profile rarely changes between jobs.

Clicking **Analyze** sends both to Claude, which returns:

- job title, company (if present), and **seniority level** (e.g. junior / mid / senior / lead)
- the skills the job requires
- the skills your profile shows
- the split: **gaps** (required, not on profile) and **matched** (required, on profile). Skills only on your profile are ignored.

### 7.2 Review the skill breakdown

Before any questions are generated, you see the breakdown, for example:

```
Senior Backend Engineer — Acme (senior)

Gaps:     [x] Kubernetes  [x] Kafka  [x] GraphQL  [ ] Terraform
Matched:  [x] C#  [x] AWS  [x] SQL

Gaps vs matched:  [=======|---]  70 / 30
Learning mode:    [on]

            [ Generate quiz ]
```

- You can **untick** skills you don't want tested.
- You can **move a skill** between gaps and matched when Claude labelled it wrong, and **add a skill** it missed by typing its name and choosing gap or matched.
- The edited breakdown is saved on the prep session and is what later quizzes for this job start from.
- A **gaps-vs-matched slider** sets the split; default **70/30**, adjustable.
- A **learning mode** toggle (see §7.4), default on.
- Edge cases: if every gap is unticked, the quiz is all matched skills, and the other way round. If nothing is ticked, Generate is disabled.

### 7.3 Generate the quiz

- **About 30 questions** (builder's call; at ~1.5–2 min each, including multi-select ones, this fits 45–60 min). Fixed count for the MVP.
- Questions are split across the ticked skills according to the slider, spread roughly evenly within each group.
- **Difficulty** is pitched at the seniority level from §7.1.
- **Concept questions only**, plain text, no code blocks.
- Each question has:
  - the skill it tests, and whether that skill is a gap or matched
  - the question text
  - exactly **4 options**
  - **one or more** correct options. When more than one is correct, the question says "Select all that apply". When exactly one is correct, it's a single choice (radio buttons).
  - a short **teaching note** (2–5 sentences) explaining why the right answers are right and the common misconception behind the wrong ones
- Generating may take a while (around a minute). The UI shows that it's working.
- The whole quiz is generated and saved before you start; you don't wait between questions.

### 7.4 Take the quiz

One question per screen, with a progress indicator ("12 / 30").

- **Learning mode ON:** pick your answer(s), click **Next** → the screen immediately shows right/wrong, highlights the correct option(s), and shows the teaching note. Click **Next** again to go to the following question.
- **Learning mode OFF:** clicking **Next** goes straight to the next question; all feedback is shown on the results screen.
- The toggle can be flipped during the quiz.
- **Scoring is all-or-nothing per question:** correct only if the selected options exactly match the correct set.
- **Each answer is saved as soon as you submit it**, so you can close the browser and resume the quiz later (you're coming back over several days).
- **Answers are final once submitted**, and there is no Back button (my call: with learning mode on you've already seen the answer, and one rule for both modes keeps it simple).
- No timer in the MVP.

### 7.5 Flag a wrong question

Every question (during the quiz when its feedback is shown, and on the results screen) has a **"This question looks wrong"** flag. For the MVP it only marks the question as flagged and saves it. Flagged questions are visibly marked in review and are **left out of the score** and out of "retake missed".

A flag belongs to the **question itself, everywhere** (my call): retakes point to the original question rather than copying it, so flagging it in a retake also flags it in the original quiz and in every other retake, and their scores update. A flag can be removed with the same control.

### 7.6 Results

After the last question:

- overall score (e.g. 21 / 30, flagged questions excluded)
- **per-skill breakdown** (e.g. "Kafka 2/5, Kubernetes 4/5, C# 5/5"), gaps and matched shown separately
- a list of every question you got wrong, each with your answer, the correct answer, and the teaching note
- **Retake missed questions**: starts a new quiz made of just the questions you got wrong, in shuffled order (builder's call: reuse the same questions, no new AI call, so it's instant and free).

### 7.7 History

A home screen listing past prep sessions (job title, company, date), and under each, its quizzes and retakes with scores. Any quiz can be opened to review its questions, answers and teaching notes, or resumed if unfinished. You can also start a **new quiz** for the same job (reusing the saved skill breakdown, so no re-analysis), which gets freshly generated questions. Earlier questions are **not** sent to Claude (decided: cheaper and simpler), so an occasional repeat is accepted.

## 8. How it's built (decided parts)

- **Backend:** Python, **FastAPI**, with **Pydantic** models describing every shape (analysis, question, quiz, answer). The same Pydantic models are used as the structured-output format for Claude, so the AI must return exactly that shape.
- **AI:** official `anthropic` Python SDK, using structured outputs (`client.messages.parse(..., output_format=<PydanticModel>)`). Models: **Claude Opus 5.5** (`claude-opus-5-5`) for the analysis, **Claude Sonnet 5.5** (`claude-sonnet-5-5`) for generating questions. Two calls: one to analyze (job + profile → skill breakdown), one to generate the quiz. The API key comes from `ANTHROPIC_API_KEY` in a backend `.env`.
- **Storage:** **SQLite**, one file next to the app, through Python's built-in `sqlite3` module (3–5 tables; no ORM).
- **Frontend:** **React + TypeScript** (Vite). Talks to the backend over a JSON API. TS types for the API can be generated from FastAPI's OpenAPI schema or written by hand (builder's call).
- **Runs locally:** one command starts the backend, one starts the frontend.

## 9. Data to keep

Roughly (builder finalizes the schema):

- **profile**: the latest pasted text or uploaded PDF
- **prep session**: job description text, extracted title/company/seniority, the skill breakdown (gaps, matched) as edited by you, created date
- **quiz**: belongs to a prep session; slider ratio, ticked skills, whether it's a retake (and of which quiz), created/completed dates
- **question**: created by the quiz that generated it; skill, gap/matched, text, 4 options, correct option indexes, teaching note, flagged
- **quiz ↔ question link**: which questions a quiz contains and in what order (a retake links to existing questions instead of copying them)
- **answer**: one per (quiz, question); selected option indexes, correct or not, answered date. Written once.

## 10. Left to the builder

- Exact prompts for the two Claude calls, and how the 30 questions are distributed across skills.
- Whether quiz generation uses one call or a few (e.g. per skill group) to keep latency and reliability reasonable, and whether to stream it.
- API routes, DB schema details, project layout, Python tooling (e.g. `uv`).
- Error handling for AI failures (timeouts, malformed output, refusals) — show a clear message and let the user retry; never save a half-built quiz.
- Visual design. Plain and readable is enough.
- Tests: backend logic that matters (scoring, slider split, retake selection, flag exclusion) gets automated tests with the Claude client mocked. No AI calls in tests.

## 11. Later (not MVP)

Code-snippet questions · avoiding repeat questions across quizzes for the same job · reading job/profile from a URL · progress charts across sessions · regenerating fresh questions for weak skills · timer · accounts, hosting and multiple users.
