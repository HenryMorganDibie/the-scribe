# The Scribe

An AI workspace that helps writers *finish* a book. Each manuscript keeps its own
chapters, sources, stories and progress, and The Scribe works from all of it: it
interviews the author (or learns from talks and drafts they already have), builds a
versioned "voice profile", and drafts chapters in that voice — retrieving the
author's own material via embeddings rather than stuffing everything into one prompt,
and remembering what earlier chapters already said.

Genre-specific behaviour comes from **packs** (`backend/app/services/packs.py`,
`frontend/src/lib/packs.ts`):

- `general` — non-fiction (memoir, business, self-help, academic, history), with quote
  verification against the book's own sources;
- `fiction` — novels and short stories, with scene plans, a timeline and POV/tense/dialogue
  signals;
- `christian` — the product's original focus: sermons, testimonies and scripture
  verification against a real verse index.
See [docs/ROADMAP.md](docs/ROADMAP.md) for where this is heading.

---

## Choose your path

This repo supports two ways of running The Scribe, and the same codebase works
for both — no separate branches or config forks.

| | **Local development** | **Railway (or similar PaaS)** |
|---|---|---|
| Use this when | Developing, testing, recording a demo | You want a live URL to share (e.g. as a portfolio link) |
| Database | Docker Compose Postgres+pgvector | Supabase (pgvector included) |
| Setup time | ~10 minutes | ~15 minutes after local setup works |
| Section to follow | [Setup](#setup) → [Running it](#running-it) | [Deploying to Render](#deploying-to-render) |

**Recommendation**: get it running locally first (it's faster to iterate and
debug), confirm the [smoke test](#1-one-command-end-to-end-smoke-test-recommended)
passes, *then* deploy to Render if you want a live link. The Render setup
reuses the same `Dockerfile`, `DATABASE_URL`-based config, and migrations —
nothing about local development changes if you never touch Render.

---

## Table of contents

- [What's actually in here](#whats-actually-in-here)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [LLM provider: Anthropic vs Groq](#llm-provider-anthropic-vs-groq)
- [Setup](#setup)
  - [1. Database (Postgres + pgvector)](#1-database-postgres--pgvector)
  - [2. Backend](#2-backend)
  - [3. Frontend](#3-frontend)
- [Running it](#running-it)
- [Using the app — a walkthrough](#using-the-app--a-walkthrough)
- [Testing](#testing)
  - [1. One-command end-to-end smoke test](#1-one-command-end-to-end-smoke-test-recommended)
  - [2. Manual curl walkthrough](#2-manual-curl-walkthrough)
  - [3. UI walkthrough (for the recorded demo)](#3-ui-walkthrough-for-the-recorded-demo)
  - [4. Backend unit tests](#4-backend-unit-tests)
- [Project structure](#project-structure)
- [Design system](#design-system)
- [Known limitations / what's stubbed](#known-limitations--whats-stubbed)
- [Deploying to Render](#deploying-to-render)
  - [1. Database: Supabase (required: pgvector)](#1-database-supabase-required-pgvector)
  - [2. Backend (Render Web Service)](#2-backend-render-web-service)
  - [3. Frontend (Vercel)](#3-frontend-vercel)
  - [4. Google Sign-In (optional)](#4-google-sign-in-optional)

---

## What's actually in here

| Feature | Where it lives |
|---|---|
| Voice Onboarding Interview (9 steps) | `frontend/src/pages/Onboarding.tsx`, `backend/app/api/routes/onboarding.py` |
| Live Voice Preview during onboarding (SSE) | `POST /api/onboarding/preview`, `generate_voice_preview_stream` in `app/services/ai/generation.py` |
| Voice DNA extraction (background job) | `backend/app/workers/tasks.py` → `extract_voice_dna_task` |
| pgvector embeddings + RAG retrieval | `backend/app/services/voice/embeddings.py`, `retrieve_relevant_context` in `generation.py` |
| Voice Brief builder (the "ghost brief") | `build_voice_brief` in `app/services/ai/generation.py` |
| LLM provider rotation (Ollama / Groq / Anthropic) | `backend/app/services/ai/llm_client.py` |
| Health checks (liveness + DB readiness) | `GET /api/health`, `GET /api/health/db` in `app/main.py` |
| Non-blocking background jobs with logging | `backend/app/utils/jobs.py` |
| Chapter memory (prior-chapter summaries) | `get_chapter_memory` in `generation.py`, `generate_chapter_summary_task` |
| Voice drift / match scoring | `score_voice_match`, `POST /api/generate/voice-check` |
| Scripture index (seeded, themed) | `backend/scripts/seed_scriptures.py`, `Scripture` model |
| Voice Evolution Timeline | `backend/app/services/voice/timeline.py`, `frontend/src/pages/VoiceProfile.tsx` |
| Manuscript Studio (drag-to-reorder chapters) | `frontend/src/pages/ManuscriptStudio.tsx` |
| Chapter Editor (TipTap) + Scribe AI sidebar | `frontend/src/pages/ChapterEditor.tsx` |
| DOCX export | `backend/app/services/export/docx_export.py` |

---

## Architecture

```
┌─────────────┐      ┌──────────────┐      ┌────────────────────┐
│   React UI   │◄────►│   FastAPI    │◄────►│  PostgreSQL +       │
│  (Vite, TS)  │ SSE  │   backend    │      │  pgvector           │
└─────────────┘      └──────┬───────┘      └────────────────────┘
                             │
                  ┌──────────┼──────────┐
                  ▼                     ▼
          ┌───────────────┐   ┌──────────────────────┐
          │ Ollama / Groq /│   │  In-process           │
          │ Anthropic      │   │  BackgroundTasks       │
          │ (rotation)     │   │  (background jobs)     │
          └───────────────┘   └──────────────────────┘
```

No separate worker process or message broker: background jobs run in the
same process as the request that triggers them, right after the response
is sent (see `app/workers/tasks.py` for why — an earlier Dramatiq+Redis
setup silently dropped every job in production, since nothing was ever
running a worker to consume the queue).

Every AI generation request (chapter draft, "continue writing", weave-story, chat)
goes through `build_voice_brief()`, which compiles:

- the author's theological lens, tone preferences, cadence description
- their signature phrases and anchor scriptures
- a 300-word "voice summary" generated once from their writing samples
- the most relevant chunks of their writing samples and testimonies, retrieved via
  pgvector cosine similarity against the current chapter's topic
- summaries of prior chapters in the same manuscript (chapter memory)

This brief is prepended to every prompt sent to Claude, so generation is grounded in
the author's actual material rather than a generic prompt template.

---

## Prerequisites

- **Python 3.11+**
- **Node.js 18+** and npm
- **PostgreSQL 15+ with the `pgvector` extension** (or use the provided `docker-compose.yml`)
- An LLM provider key — **at least one of**:
  - a **Groq API key** (`GROQ_API_KEY`, free at [console.groq.com](https://console.groq.com)) —
    the default rotation tries this first, free tier
  - an **Anthropic API key** (`ANTHROPIC_API_KEY`) — used as the rotation's
    last-resort fallback, and what to pin to (`LLM_PROVIDER=anthropic`) for a
    final demo/submission where consistent output quality matters more than cost
  - neither is strictly required if you have a local [Ollama](https://ollama.com)
    server running with any chat-capable model pulled — the rotation picks it up
    automatically

---

## LLM provider: rotation, or pin to one

The Scribe talks to its LLM through one abstraction
(`backend/app/services/ai/llm_client.py`). By default (`LLM_PROVIDER=rotate`)
it rotates across providers instead of committing to a single one:

1. **Local/free Ollama models** — whatever chat-capable models are pulled on
   `OLLAMA_BASE_URL` are discovered and benchmarked at runtime (no hardcoded
   model list), including Ollama's free cloud-hosted models (e.g.
   `gpt-oss:120b-cloud`) if you've pulled them. Skipped instantly if no
   Ollama server is reachable.
2. **Groq's free tier** — `GROQ_MODEL` first, then `openai/gpt-oss-120b` →
   `openai/gpt-oss-20b` → `qwen/qwen3.6-27b` as fallbacks if one is
   rate-limited or erroring.
3. **Anthropic** (`claude-opus-5-5`) — last resort, only reached if every
   Groq/Ollama candidate above is unavailable, and only tried at all if
   `ANTHROPIC_API_KEY` is set.

Each provider is tracked by a shared health/cooldown system (flat 60s
cooldown on a 429, exponential backoff on repeated errors), so a
rate-limited or misbehaving provider gets skipped on the next request rather
than retried blind — the same pattern used in the
[Interview Copilot](https://github.com/HenryMorganDibie/interview-copilot)
project's provider rotation. Failover is silent: `generate_chapter_stream`
and friends never see which provider actually answered mid-request, they
just get one clean stream of text.

To pin to exactly one provider instead (no rotation), set:

```env
LLM_PROVIDER=anthropic   # or "groq" — disables rotation entirely

ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-opus-5-5

GROQ_API_KEY=gsk_...
GROQ_MODEL=openai/gpt-oss-120b

OLLAMA_ENABLED=true
OLLAMA_BASE_URL=http://localhost:11434
```

Restart the backend after changing `LLM_PROVIDER` — no code changes needed.
Every `generation_logs` row records exactly which provider+model served that
specific request (e.g. `groq:openai/gpt-oss-120b`, `ollama:gpt-oss:120b-cloud`,
or `anthropic`), so you can see the real mix rotation produced, and compare
quality side-by-side across providers if you want.

**Recommendation for this project**: leave `LLM_PROVIDER=rotate` for
development and rehearsal — free, and resilient to any single provider's
rate limits going down mid-session. Switch to `LLM_PROVIDER=anthropic` for
the final demo recording and for whatever output you submit — Claude holds
the voice brief and chapter memory more consistently over full 1,500+ word
chapter generations than the free-tier alternatives.

---

## Setup

### 1. Database (Postgres + pgvector)

Easiest path — use the provided Docker Compose file, which runs Postgres with
pgvector pre-installed:

```bash
docker compose up -d
```

This starts Postgres on `localhost:5434` (user `scribe`, password `scribe`, db
`thescribe`) — port 5434, not Postgres's usual 5432, since a native (non-Docker)
Postgres install can already own 5432 on some machines, and `localhost:5432`
then silently connects to that instead of this container (wrong credentials,
no obvious error). See `docker-compose.yml`'s `postgres` service comment.

If you'd rather use Supabase or a managed Postgres, just make sure the `vector`
extension is enabled (`CREATE EXTENSION IF NOT EXISTS vector;`) — the first
migration does this automatically if your Postgres user has the privilege.

### 2. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
```

Edit `.env` (minimum needed to run locally):

```env
DATABASE_URL=postgresql+asyncpg://scribe:scribe@localhost:5432/thescribe

# Default mode rotates providers automatically, so at least one key below is
# enough to start. See "LLM provider" section above.
LLM_PROVIDER=rotate
GROQ_API_KEY=gsk_...your-key...
# ANTHROPIC_API_KEY=sk-ant-...your-key...

SECRET_KEY=generate-a-random-string-here
CORS_ORIGINS=["http://localhost:5173"]
```

Note: The `DATABASE_URL` used by the backend must be an async Postgres URL
(for example `postgresql+asyncpg://...`) when running migrations online. If
your deployment provides a sync-style URL, set `SYNC_DATABASE_URL` instead
to a sync driver URL (for offline SQL generation), or ensure `DATABASE_URL`
is normalized to an async URL in your environment.

A single `DATABASE_URL` is all the database config needed — `app/core/config.py`
normalizes whatever Postgres scheme it's given (this is what lets the exact same
`.env` structure work against Railway's or Supabase's connection strings later,
covered in [Deploying to Render](#deploying-to-render)).

Run migrations and seed the scripture index (15 hand-curated NKJV verses,
plus the full public-domain KJV Bible for `/scripture-suggest` grounding,
see [Known limitations](#known-limitations--whats-stubbed)):

```bash
alembic upgrade head
python scripts/seed_scriptures.py
```

First run seeds everything (`Seeded 15 new curated scriptures, 31089 new
full-KJV verses, backfilled text_kjv on 13 pre-existing curated rows...`).
The script is idempotent, so re-running it (it's also in `preDeployCommand`
on Render) is cheap after that.

Start the API:

```bash
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/api/docs` — you should see the full FastAPI/Swagger
docs for every route described in the table above.

Two health endpoints are useful for confirming setup:
- `GET /api/health` — basic liveness, also reports the active `LLM_PROVIDER`
- `GET /api/health/db` — confirms the database connection is alive (returns
  `503` if `DATABASE_URL` is wrong or Postgres isn't reachable)

Voice DNA extraction, embedding indexing, and chapter summaries run
automatically. No second process to start: `app/utils/jobs.py` schedules
them via FastAPI's `BackgroundTasks`, so they execute in this same
`uvicorn` process right after the triggering request's response is sent.

### 3. Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
```

`.env.local` should point at your backend:

```env
VITE_API_URL=http://localhost:8000/api
```

Start the dev server:

```bash
npm run dev
```

Visit `http://localhost:5173`.

---

## Running it

With Postgres (via `docker compose up -d`), the backend (`uvicorn`), and the
frontend (`npm run dev`) all running, you have the full stack live at
`http://localhost:5173`.

---

## Using the app — a walkthrough

This is the actual user flow, useful both for manual testing and for recording
a demo.

1. **Sign up** at `/signup` with a name, email, and password.
2. You're redirected to **`/onboarding`** — a 9-step voice interview:
   - Ministry background (free text)
   - Theological lens (Apostolic / Prophetic / Spirit-filled / Pentecostal / Word of Faith)
   - Target audience (free text)
   - Tone preferences (multi-select, order matters)
   - Preferred Bible translation
   - Signature phrases (one per line — things you say often)
   - Anchor scriptures (one reference per line, e.g. `Isaiah 61:1-3`)
   - Writing samples (paste a sermon, devotional, or social post — the more the better)
   - A personal testimony (goes straight into the Testimony Vault)

   After steps marked with a preview trigger (theological lens, tone, signature
   phrases, anchor scriptures, writing samples), the **right-hand panel streams a
   live AI-generated paragraph** showing what your voice sounds like so far. This
   updates as you provide more information — it's the most visually interesting
   part of the app to demo.

3. On completing step 9, onboarding finalizes and two background jobs fire:
   - `extract_voice_dna_task` — analyzes your writing samples and populates
     `signature_phrases`, `cadence_score`, `style_tags`, `voice_summary`, and
     additional `anchor_scriptures` on your voice profile. Also creates **Voice
     Version 1** in your evolution timeline.
   - `index_writing_samples_task` — chunks and embeds your writing samples into
     `document_embeddings` for later retrieval.

   Both run automatically, right after the response is sent — the dashboard
   briefly shows "still being processed" until they finish (usually a few
   seconds, since each is a handful of LLM calls plus embedding/DB writes).

4. **`/dashboard`** — your "Desk". Shows your Voice DNA summary (once processed)
   and your manuscripts.

5. **`/voice-profile`** — full Voice DNA: theological lens, cadence score (with a
   visual bar), signature phrases, anchor scriptures with themes, style tags, and
   the **Voice Evolution Timeline** — a version history of your profile. Each
   manual edit or accepted chapter edit creates a new version with a diff
   (phrases added/removed, cadence shift direction).

6. **`/testimonies`** — add personal stories with themes. Each one is chunked and
   embedded immediately for retrieval.

7. **`/projects`** — create a manuscript: title, genre (teaching / devotional /
   prophetic / memoir), target chapter count, and a theme description.

8. **Manuscript Studio** (`/projects/:id`) — add chapters with a title and an
   "intent" (what the chapter should accomplish). Chapters can be **drag-reordered**
   — this calls `PUT /api/projects/:id/chapters/reorder`.

9. **Chapter Editor** (`/projects/:id/chapters/:chapterId`) — the main event:
   - If the chapter is empty, a **"Generate Chapter Draft in My Voice"** button
     streams a full ~1,500–2,500 word draft, built from: the voice brief, RAG-retrieved
     writing samples and testimonies relevant to this chapter's intent, and summaries
     of all prior chapters.
   - The right sidebar ("The Scribe") has two tabs:
     - **Quick Actions**: *Continue Writing* (streams a continuation from the
       cursor), *Check My Voice* (scores the current text against your voice
       profile and gives specific feedback), *Weave In My Story* (pick a
       testimony, streams it integrated into the text), *Suggest Scripture
       Anchor* (returns 3 verified scriptures with one-click insert).
     - **Chat**: freeform conversation with "The Scribe" — it has your full voice
       brief as system context.
   - Content autosaves 2 seconds after you stop typing. **Export** downloads the
     chapter (or full manuscript, from Manuscript Studio) as a `.docx` or `.pdf`.

---

## Testing

There are three layers here: a one-command end-to-end smoke test (the fastest way
to prove everything works), manual curl calls for poking at individual endpoints,
and a small pytest scaffold for the core logic. For a reviewer demo, the smoke
test plus a short walkthrough in the UI is the strongest combination — it proves
the backend works independent of the UI, then shows the UI is just a thin layer
on top of a real system.

### 1. One-command end-to-end smoke test (recommended)

`backend/scripts/smoke_test.py` runs the entire user journey against your running
backend — signup, onboarding, live voice preview, voice DNA check, create
manuscript, create chapter, **generate a full chapter in the author's voice
(streamed)**, voice match scoring, and DOCX export. It prints readable,
narratable output at each step.

```bash
# Terminal 1
cd backend && source venv/bin/activate
uvicorn app.main:app --reload

# Terminal 2
cd backend && source venv/bin/activate
python scripts/smoke_test.py
```

Expected output (abridged):

```
============================================================
  1/8  Signing up demo author
  demo-1718...@thescribe.test
============================================================
✓ Account created. Token acquired.

============================================================
  2/8  Completing voice onboarding interview
============================================================
✓ Onboarding complete. Voice DNA is being processed...

============================================================
  3/8  Streaming live voice preview
============================================================
✓ Preview generated:

  "Let that sink in — before the foundations of the earth were laid..."

============================================================
  4/8  Checking voice profile (background DNA extraction)
============================================================
✓ Voice DNA extracted:
  Cadence score: 0.35
  Signature phrases: ['This is your set time', 'Let that sink in', ...]

...

============================================================
  7/8  Generating chapter draft in author's voice (this is the main feature)
============================================================
There is a season every called person walks through...
[full ~1,800 word chapter streams to the terminal in real time]

✓ Generated 1,847 words in 14.2s

============================================================
  8/8  Running voice match check + exporting manuscript
============================================================
✓ Voice match: 87% (Strong)
  Feedback: This passage is strongly in your voice.
✓ Manuscript exported to /tmp/the-scribe-demo-export.docx (38214 bytes)

============================================================
  DONE — full journey completed successfully
============================================================
```

This is a good script to run live on screen while narrating — it's the fastest
way to prove the system works end-to-end, including the parts (background voice
DNA extraction, embeddings, chapter memory) that aren't visually obvious in the UI.

Run it once with `LLM_PROVIDER=groq` while developing (free), then once with
`LLM_PROVIDER=anthropic` before recording your final demo to confirm output
quality on the production provider.

### 2. Manual curl walkthrough

If you want to inspect individual responses (e.g. to check the exact shape of
the voice brief, or debug a specific endpoint), the Swagger UI at
`http://localhost:8000/api/docs` lets you authenticate once and try every route
interactively. Or via `curl`:

```bash
# 1. Sign up
curl -s -X POST http://localhost:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"testpass123","full_name":"Test Author"}' \
  | tee /tmp/signup.json

TOKEN=$(python3 -c "import json;print(json.load(open('/tmp/signup.json'))['access_token'])")

# 2. Check auth works
curl -s http://localhost:8000/api/auth/me -H "Authorization: Bearer $TOKEN"

# 3. Complete onboarding (minimal data)
curl -s -X POST http://localhost:8000/api/onboarding/complete \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{
    "data": {
      "ministry_background": "I pastor a small church focused on prophetic discipleship.",
      "theological_lens": "Prophetic",
      "target_audience": "Believers who feel called but uncertain of their purpose.",
      "tone_preferences": ["Teaching", "Exhortation"],
      "preferred_translation": "NKJV",
      "signature_phrases": ["This is your set time", "Let that sink in"],
      "anchor_scriptures": ["Isaiah 61:1-3", "Jeremiah 29:11"],
      "writing_samples": ["Paste a few paragraphs of real sermon/devotional text here for best results."]
    }
  }'

# 4. Stream a live voice preview (SSE — chunks print as they arrive)
curl -N -s -X POST http://localhost:8000/api/onboarding/preview \
  -H "Authorization: Bearer $TOKEN"

# 5. Create a project
PROJECT=$(curl -s -X POST http://localhost:8000/api/projects \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Called","genre":"teaching","theme":"Finding purpose in the wilderness season","target_chapters":5}')
PROJECT_ID=$(python3 -c "import json,sys;print(json.loads('$PROJECT')['id'])")

# 6. Add a chapter
CHAPTER=$(curl -s -X POST http://localhost:8000/api/projects/$PROJECT_ID/chapters \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"The Wilderness Season","chapter_number":1,"intent":"Help the reader see their current hardship as preparation, not punishment.","key_points":["God uses wilderness seasons to prepare leaders","Isolation is not abandonment"],"anchor_scriptures":["Isaiah 61:1-3"],"testimony_ids":[]}')
CHAPTER_ID=$(python3 -c "import json,sys;print(json.loads('$CHAPTER')['id'])")

# 7. Generate the chapter (SSE stream — this is the main feature)
curl -N -s -X POST http://localhost:8000/api/generate/chapter \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d "{\"chapter_id\":\"$CHAPTER_ID\"}"
```

You should see a stream of `data: {"text": "..."}` chunks followed by `data: [DONE]`.

**If Voice DNA hasn't finished processing yet** (it runs right after onboarding
completes, usually a few seconds), the voice brief falls back to raw onboarding
answers. Generation still works, just without the extracted signature phrases,
cadence score, and voice summary layered in.

### 3. UI walkthrough (for the recorded demo)

Once the smoke test confirms the backend works, the recorded demo should walk
through the same journey in the UI, in this order — it maps directly onto the
"What it does" list on the landing page and tells a complete story:

1. **Landing page** — orient the reviewer: who this is for, what makes it different.
2. **Sign up → Onboarding** — go through 2–3 steps quickly, then pause on a step
   with a `previewTrigger` (e.g. signature phrases or writing samples) and let
   the **Live Voice Preview** stream on screen. This is the single most
   memorable moment in the demo — narrate what's happening ("it's drafting in
   real time, based only on what I've told it so far").
3. **Dashboard** — show the Voice DNA summary populating (it processes automatically, in the background).
4. **Voice Profile page** — show the full Voice DNA breakdown and the **Voice
   Evolution Timeline** — explain that this versions like commit history.
5. **Testimony Vault** — add or show a testimony.
6. **Manuscript Studio** — create a chapter, show drag-to-reorder.
7. **Chapter Editor** — the centerpiece:
   - Click **Generate Chapter Draft in My Voice** and let it stream.
   - Use **Check My Voice** to show the match score and feedback.
   - Use **Weave In My Story** to show testimony retrieval in action.
   - Use **Suggest Scripture Anchor** to show the scripture index.
   - Briefly show the **Chat** tab.
8. **Export** — download the `.docx` or `.pdf` and show the formatted result.

Keep narration focused on *why* each piece exists (the voice brief, RAG
retrieval, chapter memory) rather than just *what* it does — that's what
separates this from "I called an LLM API in a loop."

### 4. Backend unit tests

A `pytest` scaffold covers the two pieces of core logic that don't require a
live LLM call: the voice brief builder and DOCX export.

```bash
cd backend
source venv/bin/activate
pip install pytest pytest-asyncio   # if not already installed
pytest -v
```

Expand this suite as time allows — `retrieve_relevant_context` (with a seeded
test database) and the `/api/generate/*` routes with a mocked LLM client are the
next highest-value additions.

---

## Project structure

```
the-scribe/
├── docker-compose.yml          # Local: Postgres+pgvector
├── backend/
│   ├── Dockerfile                # Production container (used by Render)
│   ├── app/
│   │   ├── api/routes/          # auth, onboarding, projects, voice, generate, export
│   │   ├── core/                 # config (DATABASE_URL normalization,
│   │   │                         #   startup validation), JWT/security
│   │   ├── db/                   # async session, Base
│   │   ├── models/                # SQLAlchemy models (users, voice_profiles,
│   │   │                          #   voice_versions, document_embeddings,
│   │   │                          #   testimonies, scriptures, projects,
│   │   │                          #   chapters, generation_logs)
│   │   ├── services/
│   │   │   ├── ai/llm_client.py    # Ollama / Groq / Anthropic rotation + fallback
│   │   │   ├── ai/generation.py   # voice brief builder, chapter generation,
│   │   │   │                      #   voice preview, voice DNA extraction,
│   │   │   │                      #   voice match scoring
│   │   │   ├── voice/embeddings.py # pgvector embedding + chunking
│   │   │   ├── voice/timeline.py   # voice version snapshots + diffs
│   │   │   └── export/               # docx_export.py, pdf_export.py
│   │   ├── utils/jobs.py          # in-process background job dispatch + logging
│   │   └── workers/tasks.py       # background tasks (FastAPI BackgroundTasks,
│   │                               #   no separate worker/broker — see file docstring)
│   ├── alembic/                   # migrations (0001_initial_schema creates
│   │                               #   everything incl. pgvector index)
│   └── scripts/
│       ├── seed_scriptures.py
│       ├── data/kjv_verses.json   # full public-domain KJV Bible (seed data)
│       └── smoke_test.py          # end-to-end demo/test script
└── frontend/
    ├── vercel.json                # SPA rewrites for React Router on Vercel
    └── src/
        ├── pages/                  # Landing, Login, Signup, Onboarding,
        │                           #   Dashboard, VoiceProfile, Testimonies,
        │                           #   Projects, ManuscriptStudio, ChapterEditor
        ├── components/layout/AppLayout.tsx
        ├── components/ui/QuillLogo.tsx
        ├── stores/authStore.ts     # Zustand auth state
        ├── lib/api.ts               # axios client + SSE stream helper
        └── styles/globals.css       # design tokens / component classes
```

---

## Design system

The visual language is a study desk, not a SaaS dashboard: warm paper tones
(`paper-*`) for reading and writing surfaces, a deep warm charcoal (`study-*`)
for chrome/navigation, and a single oxidized copper-red accent (`seal-*`) used
sparingly — like sealing wax on a letter. Typefaces: **Source Serif 4** for
display headings, **Source Sans 3** for UI text, and **Lora** for the manuscript
editor and reading surfaces. All tokens are defined in
`frontend/tailwind.config.js` and the component classes (`.card`, `.btn-primary`,
`.btn-secondary`, `.scripture-block`, `.manuscript-canvas`, `.status-tag`, `.folio`)
in `frontend/src/styles/globals.css`.

---

## Known limitations / what's stubbed

- **Auth** is email/password or Google sign-in, with server-side cookie
  sessions and password reset by email (Resend). There's no email
  verification at signup yet. Authors can download all their data and delete
  their account from Settings.
- **Scripture index** is seeded with 15 hand-curated NKJV verses plus the full
  public-domain KJV Bible (`backend/scripts/seed_scriptures.py`, 31,102 verses
  total). NKJV is copyrighted and not cleared for bulk storage at this scale,
  so the LLM in `/scripture-suggest` only ever proposes a reference; the real
  verse text always comes from this table, and any reference that doesn't
  resolve to a real verse is silently dropped rather than returned.
- **Embeddings** use `sentence-transformers` (`all-MiniLM-L6-v2`, 384-dim) running
  locally on CPU — fine for demo-scale data. Locally, the first embedding call
  downloads the model (~90MB); the production `Dockerfile` pre-downloads it at
  build time so the deployed API never pays this cost at request time.
- **LLM provider**: by default the app rotates across Ollama, Groq, and
  Anthropic, or can be pinned to one via `LLM_PROVIDER` in `.env` — see
  [LLM provider: rotation, or pin to one](#llm-provider-rotation-or-pin-to-one)
  above. Groq's free tier doesn't return token usage on streamed responses,
  so cost/latency figures for Groq generations in `generation_logs` are
  estimates (word-count based), not exact; Ollama generations report real
  usage from the local API's `done` response.
- **Export** produces a clean, publisher-style manuscript as `.docx` or `.pdf`
  (`backend/app/services/export/`), both with a real table of contents for
  multi-chapter exports (a Word field for docx, resolved page numbers for
  pdf). Neither handles embedded images, but that isn't a real gap yet either:
  there's no way to add an image to a chapter anywhere in the app.
- Background jobs (voice DNA extraction, embedding indexing, chapter
  summaries) run in-process via FastAPI `BackgroundTasks`, not a separate
  worker or queue. See [Architecture](#architecture) and `app/workers/tasks.py`.

---

## Deploying to Render

The backend ships with a `Dockerfile` and `render.yaml` blueprint. Background
jobs (voice DNA, embeddings, sermon ingestion) run in-process via FastAPI
`BackgroundTasks` — there is no separate worker service or Redis dependency.
A single Render web service is all you need on the backend.

### 1. Database: Supabase (required: pgvector)

Create a free project at [supabase.com](https://supabase.com). pgvector is
enabled by default. Under **Project Settings → Database → Connection string**,
copy the **Session pooler** string (port 5432, `pooler.supabase.com` host).
This is your `DATABASE_URL`.

> **Why Supabase instead of Render's own Postgres?** Render's standard Postgres
> service does not include pgvector. Supabase's free tier does, and it's what
> this app is already running against in production.

### 2. Backend (Render Web Service)

"New → Web Service" → connect GitHub repo → **Root directory: `backend`**.

Render will detect `backend/Dockerfile` automatically.

Environment variables (Settings → Environment):

```env
DATABASE_URL=postgresql://postgres.<ref>:<password>@aws-1-*.pooler.supabase.com:5432/postgres

LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...

GROQ_API_KEY=gsk_...        # Required for sermon audio transcription (Whisper)

# Optional: enables Sign in with Google. This is the OAuth Web client ID,
# not a client secret.
GOOGLE_CLIENT_ID=1234567890-your-client-id.apps.googleusercontent.com

SECRET_KEY=<generate a long random string>
ENVIRONMENT=production
SESSION_COOKIE_SECURE=true
TRUSTED_PROXY_HOPS=2

CORS_ORIGINS=["https://your-frontend.vercel.app"]
```

`PORT` is injected by Render automatically. On every deploy, the start command
runs automatically (defined in `render.yaml`):

```bash
alembic upgrade head && python scripts/seed_scriptures.py && uvicorn app.main:app ...
```

Migrations and scripture seeding happen on every deploy — both are idempotent.
`ENVIRONMENT=production` activates `validate_for_startup()`, which refuses to
start if `SECRET_KEY` is the default placeholder (or shorter than 32
characters), `SESSION_COOKIE_SECURE` isn't `true`, or the active LLM
provider's key is missing.

Confirm once deployed:
```bash
curl https://your-api.onrender.com/api/health
curl https://your-api.onrender.com/api/health/db
```

> **Branch must be `main`.** If you see "column X does not exist" or other
> schema errors, check Render → Settings → Branch. It may point at a deleted
> feature branch that stopped receiving commits silently.

### 3. Frontend (Vercel)

`frontend/vercel.json` is already configured (Vite build, SPA rewrites, and
an `/api/*` rewrite to the Render API). Import the repo into Vercel, **set the
root directory to `frontend`**, and add:

```env
VITE_GOOGLE_CLIENT_ID=1234567890-your-client-id.apps.googleusercontent.com
```

**Leave `VITE_API_URL` unset.** Production builds then call the same-origin
`/api`, which Vercel forwards to Render. The login cookie is `SameSite=Lax`,
so if the browser calls the `onrender.com` URL directly (a different site),
the cookie is never sent back and every user is logged out right after
signing in. If your Render service isn't `the-scribe.onrender.com`, update
the rewrite destination and the CSP `connect-src` in `vercel.json`.

Then add that Vercel URL to the backend's `CORS_ORIGINS` on Render and
redeploy.

### 4. Google Sign-In (optional)

In Google Cloud Console, create an **OAuth 2.0 Client ID** of type **Web
application**. Add each local and production frontend URL under **Authorized
JavaScript origins** (for example, `http://localhost:5173` and
`https://your-frontend.vercel.app`). Set the same client ID as
`GOOGLE_CLIENT_ID` on the backend and `VITE_GOOGLE_CLIENT_ID` on the frontend.
No Google client secret is required: the backend verifies the signed Google ID
token before it creates or signs in an account.

### 5. Custom domain and email

1. **Vercel → Settings → Domains:** add the domain (and `www.`), set one as
   primary, and let the other redirect to it.
2. **Vercel → Environment Variables:** set `VITE_SITE_URL=https://yourdomain.com`
   (social preview links), plus `VITE_LEGAL_ENTITY` and `VITE_CONTACT_EMAIL`
   (shown on the Privacy and Terms pages, which show bracketed placeholders
   until these are set). Redeploy: these are read at build time.
3. **Render → the API service → Environment:** add the domain to
   `CORS_ORIGINS`, and set `FRONTEND_URL=https://yourdomain.com`.
4. **Resend:** verify the domain (it gives you DNS records to add), create an
   API key, and set `RESEND_API_KEY` and `EMAIL_FROM=The Scribe <no-reply@yourdomain.com>`
   on Render. Without the key, password reset emails are not sent, and the
   API logs a `[CONFIG WARNING]` at startup.
5. **Google Cloud Console:** add `https://yourdomain.com` (and `www.`) to the
   OAuth client's Authorized JavaScript origins.

### Notes

- **No Redis or worker service needed.** Background tasks run in-process via
  FastAPI BackgroundTasks.
- **Cold starts on free tier**: Render's free tier spins down after ~15 min
  idle. Cold starts take 30–60s. Upgrade to Starter ($7/mo) to disable this.
- `render.yaml` defines both services as a Blueprint — import this repo in
  the Render dashboard and choose "Use render.yaml" to create both services
  at once.


## Author

**Henry Dibie** — ML Systems Engineer & Data Scientist
[LinkedIn](https://linkedin.com/in/kinghenrymorgan) · [GitHub](https://github.com/HenryMorganDibie)
