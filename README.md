# PlayForge AI – Intelligent Game Content Engine

An AI Engineering portfolio project featuring a **FastAPI** backend, **Google Gemini** integration (`google-genai`), a deterministic **content evaluation & duplicate detection engine**, **SQLite + SQLAlchemy 2.x** persistence, and a **React + TypeScript + Vite** dashboard.

## Architecture

```text
PlayForgeAI/
├── backend/
│   ├── api.py                 # FastAPI REST API, CORS, persistence & history routes
│   ├── gemini_service.py      # Official google-genai SDK integration & validation
│   ├── evaluation_service.py  # Deterministic scoring (0–100) & duplicate detection
│   ├── db/
│   │   ├── database.py        # SQLAlchemy 2.x engine, session & SQLite config
│   │   ├── models.py          # GameIdeaRecord & EvaluationReportRecord models
│   │   └── repository.py      # Parameterized ORM queries & real aggregate stats
│   ├── main.py                # Local sample idea generator
│   └── lesson_02.py           # GameIdea class & JSON persistence helpers
├── frontend/
│   ├── src/
│   │   ├── components/        # Responsive sidebar navigation
│   │   ├── lib/api.ts         # Typed fetch client (VITE_API_BASE_URL)
│   │   ├── types/api.ts       # TypeScript API schema mirrors
│   │   ├── views/             # Overview, Generator, Evaluation, History
│   │   ├── styles/app.css     # Responsive UI styling
│   │   └── __tests__/         # Vitest + React Testing Library suite
│   ├── .env.example           # Frontend API base URL template
│   └── package.json
├── data/
│   ├── game_ideas.json        # Legacy sample baseline (read-only)
│   └── evaluation_benchmark.json
├── tests/                     # Pytest backend suite (isolated temp SQLite DBs)
├── docs/                      # Project documentation
├── .env.example               # Backend environment variable template
└── requirements.txt           # Python dependencies
```

## Installation

### Backend (Python 3.12)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Frontend (Node.js)
```bash
cd frontend
npm install
```

## Environment Configuration

### Backend (`.env` in project root)
```bash
cp .env.example .env
```
Key variables:
- `GEMINI_API_KEY`: Optional local key from Google AI Studio (required only for `provider="gemini"`). Never expose this key in the frontend or commit `.env`.
- `GEMINI_MODEL`: Default `gemini-3.5-flash-lite`
- `GEMINI_TIMEOUT_SECONDS`: Default `20`
- `GEMINI_TEMPERATURE`: Default `0.7`
- `DATABASE_URL`: Optional SQLAlchemy URL (defaults to `sqlite:///./data/playforge.db`)
- `CORS_ORIGINS`: Comma-separated allowed frontend origins (default `http://localhost:5173,http://127.0.0.1:5173`)

### Frontend (`frontend/.env`)
```bash
cp frontend/.env.example frontend/.env
```
- `VITE_API_BASE_URL=http://127.0.0.1:8000`

## Running Locally

### Start Backend
```bash
.venv/bin/uvicorn backend.api:app --reload
```
- API Docs (Swagger): `http://127.0.0.1:8000/docs`
- OpenAPI Schema: `http://127.0.0.1:8000/openapi.json`

### Start Frontend
```bash
cd frontend
npm run dev
```
- Dashboard URL: `http://127.0.0.1:5173`

## Running with Docker Compose

### Prerequisites
- Docker Engine 24+ and Docker Compose v2

### Environment Configuration
Copy `.env.example` to `.env` if you want to customize settings (including an optional `GEMINI_API_KEY`). `.env` is excluded from both Git and the Docker build context.

### Build & Start
```bash
docker compose up --build -d
```
- **Frontend (Nginx):** `http://localhost:8080` (proxies `/api/` to the backend service so Docker internal DNS is never exposed to the browser)
- **Backend (FastAPI loopback only):** `http://127.0.0.1:8000/health` and `/docs`

### Check Container & Migration Status
```bash
docker compose ps
docker compose exec backend alembic current
```

### Shutdown
```bash
# Stop containers (preserves SQLite volume `playforge_sqlite_data`)
docker compose down

# Stop and DELETE the persistent volume (destructive!)
docker compose down -v
```

SQLite data lives in the named Docker volume `playforge_sqlite_data` mounted at `/app/data/playforge.db`. Container startup runs `alembic upgrade head` automatically with `RUN_AUTO_INIT_DB=false` and preserves existing data.

## CI Workflow (GitHub Actions)

`.github/workflows/ci.yml` runs automatically on pushes and pull requests to `main`/`master` with `GEMINI_API_KEY=""` (no paid API calls):
1. Python 3.12 dependency install (`requirements.txt`), Alembic `upgrade` / `downgrade` / `upgrade` on a temporary SQLite DB, and `pytest -v`.
2. Node.js 22 `npm ci`, Vitest unit tests, Playwright Chromium E2E tests, and production `npm run build`.

## Optional Live Gemini Smoke Test

CI and pytest only use mocked Gemini responses. To run a single **manual** live check against Google Gemini using your local `.env`:
```bash
.venv/bin/python scripts/gemini_smoke_test.py
```
If `GEMINI_API_KEY` is unset, the script skips cleanly without making any network call. Never print or commit your API key.

## Testing & Build

### Backend Tests (Pytest)
All backend tests run against isolated temporary SQLite databases and mocked Gemini responses (no API quota consumed).
```bash
.venv/bin/pytest -v
```

### Frontend Tests, E2E & Production Build
```bash
cd frontend
npm test
npx playwright test
npm run build
```

### Database Migrations (Alembic)
```bash
# Apply migrations to HEAD (uses DATABASE_URL from .env or default SQLite)
.venv/bin/alembic upgrade head

# Check current migration revision
.venv/bin/alembic current

# Roll back one revision (use with caution on non-empty databases)
.venv/bin/alembic downgrade -1
```

## Key API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | API status, version, genres, and Gemini config boolean |
| `POST` | `/games/generate` | Generate & persist an idea (`sample` or `gemini` provider) |
| `POST` | `/games/evaluate` | Evaluate a saved or unsaved idea (0–100 score) & persist report |
| `GET` | `/games/history` | Paginated, filterable generation history (newest-first) |
| `GET` | `/games/history/stats` | Real database-derived counts & average evaluation score |
| `GET` | `/games/history/{game_id}` | Stored idea details & associated evaluation history |
| `GET` | `/games` | Legacy read-only baseline ideas from `data/game_ideas.json` |
| `GET` | `/games/{game_id}` | Single legacy baseline idea by 1-based index |
| `POST/GET` | `/experiments` | Create & list Experiment Lab experiments |
| `POST` | `/experiments/{id}/variants` | Add reproducible variant with config snapshot |
| `POST` | `/experiments/{id}/variants/{vid}/generate` | Generate & evaluate idea linked to variant |
| `GET` | `/experiments/{id}/comparison` | Sample-size-labeled evaluation & feedback comparison |
| `POST/GET` | `/games/{id}/feedback` | Submit & list real player feedback |

See [docs/Experiment-Lab.md](docs/Experiment-Lab.md) for full Experiment Lab documentation.
