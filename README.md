# EAS PoC — Exchange ActiveSync Integration

Proof-of-concept demonstrating Exchange ActiveSync (EAS) integration for contacts and calendar. Emails are out of scope.

## Quick Start

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:5173 and log in with your OWA URL (e.g. `https://mail.example.com/owa/`), username, and password.

## Services

| Service | Port | Description |
|---------|------|-------------|
| frontend | 5173 | React UI (nginx) |
| backend | 8000 | FastAPI + Swagger at /docs |
| db | 5432 | PostgreSQL (internal) |

## API

Interactive docs at http://localhost:8000/docs

All protected endpoints require header `X-Session-Id: <uuid>` obtained from `POST /api/auth/login`.

### Auth
- `POST /api/auth/login` — `{server_url, username, password}` → `{session_id}`
- `DELETE /api/auth/logout` — invalidates session

### Contacts
- `GET /api/contacts`
- `POST /api/contacts`
- `PUT /api/contacts/{server_id}`
- `DELETE /api/contacts/{server_id}`

### Calendar
- `GET /api/calendar`
- `POST /api/calendar`
- `PUT /api/calendar/{server_id}`
- `DELETE /api/calendar/{server_id}`

## Self-Signed Certificates

If your Exchange server uses a self-signed cert, set `VERIFY_SSL=false` in your `.env` file.

## EAS Protocol Notes

- Uses EAS protocol version 14.1 over plain XML (`text/xml`).
- If the server responds with `Content-Type: application/vnd.ms-sync.wbxml`, the backend will return a `501` error with instructions — WBXML support is the next implementation step for production.
- Device ID is fixed as `EASPOC001` for all sessions.

## Stack

- **Backend**: Python 3.11, FastAPI, SQLAlchemy (async), Alembic, httpx
- **Database**: PostgreSQL 15
- **Frontend**: React 18, Vite, TypeScript, Tailwind CSS
