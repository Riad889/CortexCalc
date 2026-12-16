# CortexCalc

CortexCalc is a full-stack conversational calculator. A React chat interface
streams requests to a Django REST backend, where an agent can use calculator
tools and an OpenAI-compatible local model such as LM Studio to answer
questions.

## Features

- Anonymous, persistent chat sessions
- Live agent and calculator activity through Server-Sent Events
- Conversation history and editable session titles
- Token-aware context and conversation summarization
- Calculator tools for arithmetic and expression evaluation
- Responsive React UI with persistent light and dark themes

## Stack

- Frontend: React 19, Vite, Material UI, TanStack Query, Zustand
- Backend: Django 6, Django REST Framework, Pydantic
- Database: PostgreSQL
- Local model: Any OpenAI-compatible endpoint, including LM Studio
- Package and test tooling: `npm`, `uv`, and `pytest`

## Repository layout

```text
backend/   Django REST API, agent loop, tools, and persistence
frontend/  React chat application
```

Component-specific setup and architecture notes are available in
[backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

## Prerequisites

- Python 3.15+
- `uv`
- Node.js and npm
- PostgreSQL
- An OpenAI-compatible local model server

## Quick start

### 1. Configure PostgreSQL

Create a PostgreSQL database for the backend. The default database settings are:

```text
Database: cortexcalc
User: postgres
Password: postgres
Host: localhost
Port: 5432
```

Update `backend/settings.toml` or provide environment variables for your local
PostgreSQL instance. Keep secrets in the ignored `backend/.secrets.toml` file.

### 2. Configure the model

Start LM Studio or another OpenAI-compatible server and set the model base URL
and model name in `backend/settings.toml`:

```toml
[lmstudio]
base_url = "http://localhost:1234/v1"
model = "your-model-name"
api_key = "lm-studio"
timeout = 120.0
```

`LM_STUDIO_BASE_URL`, `LM_STUDIO_MODEL`, `LM_STUDIO_API_KEY`, and
`LLM_TIMEOUT` can also be set as environment variables.

### 3. Start the backend

From the repository root:

```powershell
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

The API will be available at `http://localhost:8000`.

### 4. Start the frontend

In a second terminal, from the repository root:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. The Vite development server proxies `/api`
requests to `http://localhost:8000` by default.

## Configuration

The backend reads `backend/settings.toml`, then `backend/.secrets.toml`, and
supports environment variable overrides. Key settings include:

| Setting | Purpose | Default |
|---|---|---|
| `DJANGO_DEBUG` | Django debug mode | `true` |
| `POSTGRES_DB` | PostgreSQL database name | `cortexcalc` |
| `POSTGRES_USER` | PostgreSQL user | `postgres` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `postgres` |
| `POSTGRES_HOST` | PostgreSQL host | `localhost` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `LM_STUDIO_BASE_URL` | OpenAI-compatible API base URL | `http://localhost:1234/v1` |
| `LM_STUDIO_MODEL` | Model served by LM Studio | Project-specific default |
| `LLM_TIMEOUT` | Model request timeout in seconds | `120` |
| `MAX_AGENT_ITERATIONS` | Maximum agent/tool loop iterations | `8` |
| `CONTEXT_WINDOW_TOKENS` | Model context limit used for context building | `8192` |

Set `VITE_API_BASE_URL` in `frontend/.env` to change the backend URL. The
frontend uses the Vite proxy during development.

## API

The backend exposes session and message endpoints under `/api/v1/`:

- `POST /api/v1/sessions/` create a session
- `GET /api/v1/sessions/{session_id}/` retrieve session metadata
- `PATCH /api/v1/sessions/{session_id}/` rename a session
- `DELETE /api/v1/sessions/{session_id}/` delete a session and its history
- `GET /api/v1/sessions/{session_id}/messages/` retrieve message history
- `POST /api/v1/sessions/{session_id}/messages/` send a message
- `POST /api/v1/sessions/{session_id}/messages/stream/` stream a message as SSE

## Checks

Backend tests:

```powershell
cd backend
uv run pytest
```

Frontend checks:

```powershell
cd frontend
npm run test
npm run lint
npm run format:check
npm run build
```

## Security and privacy

Sessions are anonymous and identified by UUID. Session IDs function as
capability-like identifiers: anyone who obtains an ID may be able to read or
delete that conversation. Do not expose session IDs or secrets in logs,
screenshots, or source control.
