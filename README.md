# AI Tutor MVP

A goals tutor for one learner at a time. Next.js hosts the learner lesson, the parent portal, the course creator, and AI Test Children. FastAPI is the system of record for students, courses, sessions, and transcripts. Postgres stores them. A browser refresh is not enough after a schema change: the API must be migrated. The seed inserts learners and the default tutor profile. It does not write courses.

There is no login. The learner page is a name picker. Admin is a separate URL.

## Layout

- `apps/web` — Next.js App Router. `/` redirects to `/learn`. `/kc-studio` is KC Course Creator, `/kc-creator` redirects there, and `/kc-tutor` is the goals tutor. `/admin/kc-chats` reads KC Tutor transcripts. `/parent` is the parent portal. `/kc-test-children` is AI Test Children.
- `apps/api` — FastAPI, SQLAlchemy, Alembic. The only writer to Postgres.
- `docker-compose.yml` — local Postgres.

The tutor model defaults to GPT-6 Luna (`gpt-6-luna`). `gpt-4o-mini` stays a current menu choice. The chat route reads `OPENAI_API_KEY` and returns a clear error when it is missing. Do not invent a key.

KC Course Creator and KC Tutor can also pick `~deepseek/deepseek-flash-latest`. That call goes to OpenRouter and reads `OPENROUTER_API_KEY`. A missing OpenRouter key fails only that model. OpenAI models still use `OPENAI_API_KEY`. New courses use learning goals (`lesson_format=items`). Live lessons use the goals tutor (`recipe=item_walk`).

## Goals lessons

A ready course stores a learning spec on each lesson: a big question, three to five must-have outcomes, and three to seven key items. The tutor walks those outcomes in the lesson thread. Questions and on-screen checks live in that thread. The wording of a reply comes from the model. The score stays on the server.

The tester Feedback popup on KC Tutor stays text-only and for testing.

## Prerequisites

- Node.js 22+
- Python 3.12
- Docker, for Postgres

## Setup

From the repo root:

```bash
docker compose up -d
python3 -m venv apps/api/.venv
source apps/api/.venv/bin/activate
pip install -r apps/api/requirements.txt
cp .env.example .env
cp .env.example apps/web/.env.local
```

Put your real key in both copies:

```bash
OPENAI_API_KEY=sk-...
```

Leave it empty if you only want to boot the screens. Chat will fail with the missing-key message until you set it and restart Next.js.

`OPENROUTER_API_KEY` is optional until a picker is set to `~deepseek/deepseek-flash-latest`. Leave it empty. Do not commit a key.

## Run

Terminal 1, API:

```bash
source apps/api/.venv/bin/activate
cd apps/api
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

`alembic upgrade head` and `python -m app.seed` stay the API pre-deploy. A local refresh of the Next.js page is not enough. The Render API pre-deploy remains `alembic upgrade head && python -m app.seed`.

The seed inserts Iron Man, Storm, Spider-Man, and Wolverine when they are missing, and inserts the default tutor profile when it is missing. It does not write courses. A saved tutor profile is not overwritten.

Terminal 2, web:

```bash
npm install
npm run dev --workspace web
```

- Learner: http://localhost:3000/learn
- Parent portal: http://localhost:3000/parent
- KC transcripts: http://localhost:3000/admin/kc-chats
- KC Course Creator: http://localhost:3000/kc-studio
- KC Tutor: http://localhost:3000/kc-tutor
- AI Test Children: http://localhost:3000/kc-test-children
- API docs: http://localhost:8000/docs

## Try a goals lesson

1. Open `/learn` and choose Storm. Open a ready goals course, then a lesson.
2. Inside a lesson, the chat and the composer fill the page. The tutor teaches the stored outcomes. A quick check is marked from the picked choice.
3. Open `/admin/kc-chats`, filter to Storm, and open the lesson. The transcript is the rows FastAPI stored. The prompt button on a turn opens the system prompt and the messages that turn sent to the model.
4. KC Course Creator (`/kc-studio`) drafts outcomes and key items. Mark ready is what makes the course appear in KC Tutor.

Add child asks for a name and an age. Reading level and interests are edited from Settings after the child is selected. Persona, vocabulary register, interest weaving, metaphors, sidekick, and the overarching teaching policy are on `/admin/agent-customizations`. That page saves one profile and every student uses it.

## Render

To verify a rollout, request `GET /health/revision` on the API service. It reports the deployed Git commit (if the host supplies it) and the Alembic revisions read from the connected database. Compare those values with the release commit and `alembic heads` on that revision. `GET /health` remains the lightweight liveness check.

The research deploy keeps the API bind on `0.0.0.0:$PORT`. Startup migrate still runs because the Free research API has no pre-deploy command. Production and any paid API that can run pre-deploy keep `alembic upgrade head && python -m app.seed`. That seed inserts the four learners and the default tutor profile. It does not write courses, and it does not overwrite a saved tutor profile.
