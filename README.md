# AI-Powered Ticket Management

Role-based **customer support ticketing** plus **bus trip booking**, built for the **AI-First Software Engineer** assessment at **IT Magnet** (candidate: **Soykot Podder**).

The backend is **FastAPI** with **PostgreSQL** and **Redis**; the UI is **React + TypeScript + Vite**. Support tickets are enriched with **AI classification** (OpenAI when configured, otherwise a deterministic fallback). A **conversational assistant** helps passengers with travel questions and can link to an open support ticket.

### Live deployment

| Environment | URL |
|-------------|-----|
| **Frontend** (Vercel — Bus tickets UI) | [https://ai-powered-ticket-management.vercel.app/](https://ai-powered-ticket-management.vercel.app/) |
| **Backend API** (Render — FastAPI) | [https://ai-powered-ticket-management-8lgt.onrender.com/](https://ai-powered-ticket-management-8lgt.onrender.com/) |
| **OpenAPI / Swagger** | [https://ai-powered-ticket-management-8lgt.onrender.com/docs](https://ai-powered-ticket-management-8lgt.onrender.com/docs) |

**Vercel → API:** in the Vercel project, set **`VITE_API_BASE`** (no trailing slash) to your Render API origin—for example `https://ai-powered-ticket-management-8lgt.onrender.com`—for **All Environments** (or at least **Production** and **Preview**), then **redeploy** so Vite embeds it in the build. **Render → CORS:** set `CORS_ORIGINS` to include `https://ai-powered-ticket-management.vercel.app` and keep `CORS_ORIGIN_REGEX` so **preview** deploys (`*.vercel.app`) are allowed (see root `.env.example`).

---

## Features

### Support tickets

- Create tickets with rich optional **booking context** (route, seats, payment, operator, etc.) for AI and staff.
- **Status** workflow (`open`, `in progress`, `resolved`, `closed`), **priority**, **category**, assignment to agents.
- **Admin dashboard**: aggregates by status, priority, department queue, sentiment; user and ticket management.
- **Caching** for ticket list reads (Redis) with invalidation on writes.

### AI

- **On create**: classifies the ticket into **primary category**, **multi-label issues**, **priority**, **sentiment**, suggested **routing department**, and **extracted entities** (e.g. bus name, route, travel date). Stored on the ticket for audit and analytics.
- **OpenAI** (`gpt-4o-mini` by default, JSON mode) when `OPENAI_API_KEY` is set; on failure or missing key, **keyword / rules-based** classifier.
- **Assistant** (`/api/v1/assistant/chat`): contextual replies using the same classifier plus intents; optional linked support ticket; natural-language **bus search** hooks where implemented.

### Bus transport (product module)

- **Routes, buses, trips**, seat maps (`available` / `booked` / `reserved`).
- **Online booking** (customers) and **counter sales** (agents: walk-in / linked buyer), payment states, **printable HTML ticket** with QR-related payload.
- **Agent commission** tracking and payout requests; admin transport CRUD.
- **Concurrent seat safety**: selected `trip_seats` rows are locked with `SELECT … FOR UPDATE` during booking; first transaction to commit wins; the other request receives a clear “seat not available” style error. **`UNIQUE (trip_id, seat_number)`** on seat rows. Requires a transactional SQL engine (**PostgreSQL** recommended).

### Platform

- **JWT** authentication; roles `admin`, `agent`, `customer`.
- **Profile avatars** (shown on printable bus tickets when set); agent KYC-style **agent_profiles** for counter staff.
- **CORS** tuned for local Vite and Vercel (including preview URL regex).
- **Idempotency-Key** header on transport booking POST for safe retries.

---

## Tech stack

| Layer | Choices |
|--------|---------|
| **API** | Python 3, **FastAPI**, Pydantic v2, **Uvicorn** |
| **ORM / DB** | **SQLAlchemy 2** (async), **asyncpg**, PostgreSQL |
| **Cache** | **Redis** (ticket list cache, booking idempotency, transport search cache) |
| **Auth** | JWT (python-jose), bcrypt passwords |
| **AI / HTTP** | **httpx** → OpenAI Chat Completions (optional); structured Pydantic outputs |
| **Extras** | segno (QR-related payloads), python-multipart, email-validator |
| **Frontend** | **React 18**, **TypeScript**, **Vite 5**, **React Router 6** |
| **Ops** | Lifespan schema ensure + `create_all`; optional bootstrap admin from env |

Dependencies: see `requirements.txt` (backend) and `Frontend/package.json` (frontend).

---

## System design (separate document)

Architecture (C4-style context, containers, components), UML sequence diagrams for ticket creation and concurrent seat booking, and the logical data model (ER, table inventory, integrity rules) live in:

**[docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md)**

Diagrams are Mermaid-based; they render on GitHub or can be exported from [mermaid.live](https://mermaid.live).

---

## API surface (summary)

Base path: **`/api/v1`**.

- **Auth**: register, login, JWT bearer on protected routes.
- **Tickets**: CRUD-style listing and updates for roles; create runs **AI classification** pipeline.
- **Admin**: dashboard metrics, users, tickets, transport admin, commission payouts, media helpers.
- **Transport**: public trip search/detail, bookings (with optional `Idempotency-Key`), my bookings, printable ticket HTML, agent cash confirm, commission account.
- **Assistant**: chat endpoint returning reply + structured analysis.
- **OpenAPI**: `/docs` (Swagger) when the API is running.

---

## Local development

**Prerequisites:** Python 3.11+, Node 18+, PostgreSQL, Redis.

**Backend** (repo root):

```sh
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp .env.example .env    # edit DATABASE_URL, REDIS_URL, JWT_SECRET_KEY, optional OPENAI_API_KEY
uvicorn main:app --reload --port 8000
```

**Frontend** (`Frontend/`):

```sh
cd Frontend
npm install
npm run dev
```

By default the Vite dev server proxies **`/api`** to the backend (see `Frontend/vite.config.ts`). For production builds, set **`VITE_API_BASE`** to your API origin (see `Frontend/src/config.ts`).

Full environment reference: **`.env.example`**. User-facing flows: **`docs/USER_GUIDE.md`**, admin: **`docs/ADMIN_GUIDE.md`**.

---

## Deployment notes

- **API**: any ASGI host (e.g. Render, Railway, Fly) with `DATABASE_URL` and `REDIS_URL` set; run `uvicorn main:app`.
- **Frontend (Vercel)**: deploy the **`Frontend/`** directory as the Vite app. Set **`VITE_API_BASE`** in **Project → Settings → Environment Variables** (e.g. **All Environments**) to your public API URL, then **redeploy** so the client bundle includes it. See `Frontend/.env.example` and `Frontend/src/config.ts`.
- **CORS (Render)**: the browser calls the API from an **origin** (`https://…vercel.app`). Set **`CORS_ORIGINS`** to your production UI origin (comma-separated, no trailing slashes). Keep **`CORS_ORIGIN_REGEX`** for Vercel preview URLs unless you disable previews. Do **not** set `CORS_ORIGIN_REGEX` to an empty string on Render unless you intend to block all regex-based origins. Defaults match `app/core/config.py` and `.env.example`.
- **Uploads (`MEDIA_ROOT`)**: user avatars and agent photos are stored on the **local filesystem** under `uploads/` by default. On hosts with an **ephemeral disk** (typical Render web services), files disappear on redeploy while `users.avatar_url` may still point at old paths — the API then omits broken avatar URLs in JSON and tickets; for durable avatars attach a **persistent disk** to the service or use object storage (S3/R2) and store public URLs.

---

## Submission links (fill in)

| Item | URL |
|------|-----|
| GitHub repository | `<your-repo-link>` |
| Live frontend (Vercel) | [https://ai-powered-ticket-management.vercel.app/](https://ai-powered-ticket-management.vercel.app/) |
| Live backend API (Render) | [https://ai-powered-ticket-management-8lgt.onrender.com/](https://ai-powered-ticket-management-8lgt.onrender.com/) |
| API docs (Swagger) | [https://ai-powered-ticket-management-8lgt.onrender.com/docs](https://ai-powered-ticket-management-8lgt.onrender.com/docs) |
| Portfolio / resume | `<optional>` |

**Demo credentials** (after seed / bootstrap): document admin, agent, and customer test accounts here for reviewers.

---

## License / attribution

Assessment submission — IT Magnet **AI-First Software Engineer** track.