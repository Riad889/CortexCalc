# CortexCalc frontend

The frontend is a JavaScript React app built with Vite. It provides the
responsive chat shell, persistent light and dark MUI themes, API-backed
anonymous sessions with rename support, persisted conversation history, and
message composition. Message requests run as Celery jobs; the frontend polls
their status and ordered progress events to show live tool calls and results
without exposing private model reasoning.

The browser stores the known anonymous session IDs, active session pointer,
and theme preference in local storage; messages and conversation titles remain
in the backend. Since there is no authentication, anyone who obtains a session
ID may be able to access that conversation.

## Setup

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

Set `VITE_API_BASE_URL` in `.env` to the Django backend URL. The current shell
uses Vite's `/api` development proxy to avoid cross-origin issues. In
production, serve the frontend and backend on the same origin or configure
the backend to allow the frontend origin.

## Checks

```powershell
npm run lint
npm run format:check
npm run build
```
