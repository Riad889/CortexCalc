# CortexCalc backend

The backend uses Django, Django REST Framework, PostgreSQL, and `uv`. Anonymous
conversation sessions are identified by UUIDs; there is no login or
authentication feature. Anyone who obtains a session UUID may be able to read
or delete that conversation, so treat UUIDs as sensitive capability-like
identifiers.

## Local setup

Install PostgreSQL and create a database, then update `settings.toml` with
your local database and LM Studio settings. Keep secrets such as
`DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` out of version control; override
them in the ignored `.secrets.toml` file or through environment variables.
Dynaconf loads `settings.toml`, then `.secrets.toml`, then environment
variables. Database and LM Studio options are grouped under `[database]` and
`[lmstudio]`; their existing environment variable names (such as
`POSTGRES_DB` and `LM_STUDIO_MODEL`) remain supported.

From this directory:

```powershell
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

For asynchronous background work, set `CELERY_BROKER_URL` to a reachable Redis
instance and start a worker in another terminal:

```powershell
uv run celery -A config worker --loglevel=info
```

The `docker-compose.yml` in this directory runs PostgreSQL, Redis, the API, and
the worker together. It is the recommended local setup for exercising tasks.
The example task can be queued from Django code with
`conversations.tasks.enqueue_example_task(payload)`.

The default settings connect to PostgreSQL at `localhost:5432`. Database
connection settings are in `[database]`; `DJANGO_DEBUG` and
`DJANGO_ALLOWED_HOSTS` configure Django. For example, set
`LM_STUDIO_MODEL=your-model` in the environment to override its TOML value.

Set `LM_STUDIO_BASE_URL` (including the OpenAI-compatible `/v1` path) and
`LM_STUDIO_MODEL` to use the local model. `LM_STUDIO_API_KEY` is optional;
`LLM_TIMEOUT` defaults to 60 seconds and `MAX_AGENT_ITERATIONS` defaults to 8.
Set `CONTEXT_WINDOW_TOKENS` to the loaded model's context limit;
`LLM_MAX_OUTPUT_TOKENS` defaults to 1024, with a 512-token safety margin.
Context counting uses configurable `TOKENIZER_ENCODING` (default
`cl100k_base`). This is a token-based estimate and may differ from a local
model's tokenizer; use a larger safety margin when the exact tokenizer is
unknown.

`CELERY_BROKER_URL` defaults to `redis://localhost:6379/0`. Compose sets it to
the internal Redis service URL automatically.

Calculation operands and results use IEEE-754 double-precision floating point,
matching Python's `float` behavior. Inputs and results must be finite; division
by zero and arithmetic overflow are reported as tool errors.

## Code layout

- `conversations/urls.py` maps API paths to the conversation views.
- `conversations/views.py` handles HTTP validation, response formatting, and
  streaming events.
- `conversations/services/application.py` coordinates session and message
  operations.
- `conversations/services/memory.py` keeps the memory-service interface used by
  the application service and delegates to focused services:
  - `context.py` builds token-aware context and manages conversation summaries.
  - `persistence.py` saves messages, tool exchanges, and calculation records.
- `agent/` contains the model client, agent loop, calculator tools, and context
  building/token counting.

## Simple mental model

For a chat message, use this reading order:

1. `conversations/views.py`
   - HTTP validation and response formatting only.
2. `conversations/services/application.py`
   - Coordinates one message request from start to finish.
3. `conversations/services/memory.py`
   - Small facade for context building and database persistence.
4. `conversations/services/context.py`
   - Decides what conversation history the model should receive.
5. `agent/orchestration.py`
   - Runs the model/tool loop.
6. `agent/llm_client.py`
   - Talks to LM Studio over HTTP.
7. `agent/tool_executor.py` and `agent/tools.py`
   - Validate and execute calculator calls.
8. `conversations/services/persistence.py`
   - Writes the assistant/tool exchange and calculation records.

The main abstractions intentionally stay thin:

- **Django models** represent stored data.
- **Services** coordinate a small area of the backend.
- **Dataclasses** group values that travel together, such as a tool outcome.
- **Protocols** describe the small interface test clients and real clients share.
- **Pydantic validators** validate external model and tool data.

For a message request:

1. `urls.py` routes to `views.py`, which validates the request.
2. `services/application.py` coordinates the use case through
   `services/memory.py`.
3. `services/context.py` prepares context; `agent/` runs the model and tools.
4. `services/persistence.py` stores the generated messages and calculations.

## API

- `POST /api/v1/sessions/` creates an anonymous session.
- `GET /api/v1/sessions/{session_id}/` retrieves session metadata.
- `GET /api/v1/sessions/{session_id}/messages/` returns paginated history.
- `POST /api/v1/sessions/{session_id}/messages/` runs the agent and returns
  persisted messages, tool activity, and the final response.
- `POST /api/v1/sessions/{session_id}/messages/stream/` streams agent and
  calculator activity as Server-Sent Events.
- `DELETE /api/v1/sessions/{session_id}/` deletes the session and its history.

The regular message endpoint is synchronous; the stream endpoint emits
`agent_started`, `tool_started`, `tool_completed`, `tool_failed`, `message`,
`agent_completed`, and `agent_error` events. Events expose explicit tool calls
and results, never private model reasoning.

The stream endpoint accepts a `POST`, so consume it with `fetch` and read the
response stream rather than using the browser's GET-only `EventSource` API.
Each SSE event has an `event` name and a JSON `data` payload. Tool events
include the call ID, tool name, and raw arguments; completion events include
the result, while failures include an error message. The final `message` event
contains the persisted assistant message ID, role, and content. `agent_error`
contains a stable error code and a user-facing message.

## Background task tracking

`BackgroundTaskRun` stores the Celery task UUID as its primary key along with
the task name, queued/running/succeeded/failed status, lifecycle timestamps,
and result or error message. The example task and enqueue helper are in
`conversations/tasks.py`; chat endpoints continue running synchronously or
streaming as before.

This follows a common durable-work pattern: keep Redis for broker delivery and
keep application-visible task lifecycle data in the relational database.
Treat the task ID as a correlation key, not an exactly-once guarantee.
Production task handlers should be idempotent and safe to retry, and task
records should have an explicit retention policy as their volume grows.

## Tests

Tests use an in-memory SQLite database so model and service tests do not need a
running PostgreSQL server:

```powershell
uv run pytest
```

The default runtime database remains PostgreSQL.
