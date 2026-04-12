# AI-Powered Ticket Management

Bus ticketing, **support tickets**, and an **AI travel / support assistant** — a full-stack app with a **FastAPI** API (async SQLAlchemy + PostgreSQL + Redis) and a **React + Vite** frontend.

---

## Screenshots

| Passenger login | Travel assistant (chat) | Admin |
| :-------------: | :---------------------: | :---: |
| ![Passenger login](image/Passanger_login.PNG) | ![Assistant chat](image/chat.PNG) | ![Admin dashboard](image/Admin.PNG) |

*Figures: sign-in, in-app **Help** assistant, and **Admin** operations area.*

---

## What this repo includes

- **Accounts:** register, login, JWT-protected routes; roles `admin`, `agent`, `customer`.
- **Transport:** buses, routes, trips, seat maps, bookings, agent desk flows, trip search (with Redis-backed caching where configured).
- **Support tickets:** create and track tickets; AI-assisted classification and routing metadata when `OPENAI_API_KEY` is set (keyword fallback otherwise).
- **Assistant:** `/support-assistant` full page + floating **Help** chat — natural-language bus search, weather/timing tips, optional pasted-ticket scan, and ticket drafting (sign-in to file).

---

## Tech stack

| Layer | Choice |
|--------|--------|
| API | FastAPI, Pydantic v2, `uvicorn` |
| Database | PostgreSQL via `asyncpg` + SQLAlchemy 2.0 async |
| Cache | Redis (`redis.asyncio`) — trip search cache, idempotency, etc. |
| Auth | JWT (`python-jose`), bcrypt passwords |
| Frontend | React 18, Vite, React Router |
| AI (optional) | OpenAI HTTP API for classification + chat when key is present |

---

## Quick start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** (for the frontend)
- **Docker** (for PostgreSQL + Redis), or your own instances

### 1. Clone and environment

```bash
git clone <your-fork-or-repo-url>
cd AI-powered-ticket-management-
```

Copy env templates and edit values:

- Repo root: copy [`.env.example`](.env.example) → `.env` (database, Redis, JWT, optional `OPENAI_API_KEY`, CORS, bootstrap admin, etc.).
- Frontend: copy [`Frontend/.env.example`](Frontend/.env.example) → `Frontend/.env` — set `VITE_API_BASE` to your API URL in production (e.g. `https://your-api.onrender.com` with **no** trailing slash).

### 2. Start PostgreSQL and Redis

```bash
docker compose up -d postgres redis
```

(Or use the full stack including the API container: `docker compose up -d` — see [`docker-compose.yml`](docker-compose.yml).)

### 3. Backend

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- **OpenAPI:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- On first startup the app runs lightweight schema ensure steps (see `app/db/ensure_schema.py`).

### 4. Frontend

```bash
cd Frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). With the default Vite proxy, `/api` is forwarded to `http://127.0.0.1:8000`.

---

## Configuration highlights

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | Async PostgreSQL URL (see `.env.example` for `asyncpg` form). |
| `REDIS_URL` | Cache and helpers; tune timeouts via `REDIS_*` in `.env.example` if Redis is slow or remote. |
| `JWT_SECRET_KEY` | **Must** be strong in production. |
| `OPENAI_API_KEY` | Optional; richer ticket classification and assistant replies. |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | Optional first admin seed in dev. |
| `VITE_API_BASE` | Frontend-only: production API origin for the browser. |

---

## Tests

```bash
pytest
```

---

## Repository layout (short)

```text
main.py                 # ASGI app entry (re-exports app)
app/                    # FastAPI routers, features, DB, services
Frontend/               # Vite + React UI
image/                  # README screenshots (login, chat, admin)
docker-compose.yml      # Postgres, Redis, optional API service
```

---

## Deployment notes

- **API:** any ASGI host (Render, Fly, Docker, etc.) with `DATABASE_URL` and `REDIS_URL` reachable from the API process.
- **Frontend (e.g. Vercel):** set `VITE_API_BASE` to the public API URL and ensure the API **CORS** settings allow your site origin (see `CORS_ORIGINS` / `CORS_ORIGIN_REGEX` in `.env.example`).

---

## Documentation

| Guide | Description |
|--------|-------------|
| [User guide](docs/USER_GUIDE.md) | Passengers: search, book, **My bookings**, profile, assistant & Help chat. |
| [Admin guide](docs/ADMIN_GUIDE.md) | Admins: dashboard, buses, routes, trips, bookings, commissions, users. |

---

## Credits

Built as an **AI-first ticket and transport** demo: support routing, bus search, and passenger-facing assistant in one codebase.

If you add more screenshots, place them under [`image/`](image/) and extend the table above — use **relative paths** like `image/yourfile.png` so they render on GitHub.
