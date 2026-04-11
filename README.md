# AI-Powered Ticket Management (FastAPI)

Production-oriented, AI-first customer ticket management system using **FastAPI + asyncio + Redis cache + PostgreSQL (Docker)**, designed with a roadmap for **10M users**.

Built for the IT Magnet AI-First Software Engineer assessment.

## What This Project Delivers

- Role-based user management (`admin`, `agent`, `customer`)
- Admin portal for user and ticket operations
- AI ticket classification from natural language descriptions
- Persistent storage with PostgreSQL
- High-performance async API with FastAPI
- Cache layer with Redis for hot reads and rate reduction
- Horizontal scalability strategy (10M users)
- Database sharding and partitioning strategy

## Tech Stack (Fixed)

- **Backend API:** FastAPI (Python 3.11+)
- **Async Runtime:** `asyncio`, `uvloop` (optional in Linux), async endpoints
- **DB:** PostgreSQL (running in Docker)
- **ORM/DB Layer:** SQLAlchemy 2.0 async + `asyncpg`
- **Cache / Queue Backbone:** Redis (Docker)
- **Auth:** JWT (access + refresh), password hashing with `passlib`/`bcrypt`
- **Background Jobs:** Celery or Dramatiq (Redis broker) for AI classification and heavy tasks
- **Migrations:** Alembic
- **Containerization:** Docker + Docker Compose
- **Reverse Proxy (production):** Nginx / Traefik

## Core Features

### 1) User Management and RBAC
- Register/login/logout with secure token flow
- Role-based authorization middleware/dependencies
- Admin user lifecycle control (create/disable/assign role)

### 2) Ticket Management
- Create/update/assign/resolve tickets
- Status flow: `open -> in_progress -> resolved -> closed`
- Internal notes, public replies, full audit timeline

### 3) AI Classification
- On ticket creation, queue async AI classification job
- Predict:
  - category (billing, technical, account, etc.)
  - priority (low, medium, high, critical)
  - optional sentiment
- Store model output, confidence, and raw payload for traceability

### 4) Admin Portal
- Dashboard: ticket KPIs, workload, SLA risk
- User management panel
- Ticket filtering/search panel

### 5) Cache-Accelerated Reads
- Redis caching for:
  - dashboard metrics
  - frequent ticket list queries
  - user profile/session metadata
- Cache invalidation on write events

## Async-First Architecture (FastAPI + asyncio)

1. Client calls FastAPI endpoint.
2. Endpoint performs non-blocking DB I/O via SQLAlchemy async engine.
3. API returns quickly; heavy tasks are pushed to background worker queue.
4. Worker performs AI classification and updates ticket fields asynchronously.
5. Frequently accessed read paths use Redis cache first, then fallback to DB.

### Why asyncio here?
- Handles many concurrent I/O-bound requests efficiently
- Better throughput for API + DB + Redis-heavy workloads
- Lower thread overhead than sync-only design

## 10M User Scalability Plan

### A) Application Scalability
- Stateless API services (FastAPI) behind load balancer
- Horizontal scaling with multiple replicas/pods
- Separate read-heavy and write-heavy API paths if needed
- Rate limiting and request throttling at gateway level

### B) Database Strategy (PostgreSQL)
- Start with strong indexing + query optimization
- Use **partitioning** for very large tables (`tickets`, `ticket_events`) by date or tenant
- Add **read replicas** for heavy read traffic
- Move to **sharding** when a single primary becomes bottleneck

### C) Sharding Strategy
- Recommended shard key: `tenant_id` (or `organization_id`)
- Consistent hash / range-based shard routing via app-level shard router
- Keep tenant-bound data co-located for query efficiency
- Maintain central metadata catalog:
  - tenant -> shard mapping
  - shard health and failover state

### D) Cache and Data Access
- Redis as L1 read cache
- Cache key examples:
  - `ticket:list:{tenant_id}:{filter_hash}`
  - `ticket:detail:{ticket_id}`
  - `dashboard:kpi:{tenant_id}`
- Short TTL + event-driven invalidation to prevent stale-heavy behavior

### E) Queue and Worker Separation
- API nodes only serve requests
- Worker nodes process AI, notifications, reports
- Autoscale workers independently based on queue depth

### F) Observability and Reliability
- OpenTelemetry tracing
- Centralized logs (ELK/Grafana Loki)
- Metrics: p95 latency, DB pool usage, cache hit ratio, queue lag
- Circuit breaker + retries for external AI provider failures

## Data Model (Initial)

- `users` (id, tenant_id, name, email, password_hash, role, status, created_at)
- `customers` (id, tenant_id, name, email, phone, company, created_at)
- `tickets` (id, tenant_id, customer_id, title, description, category, priority, status, assigned_to, created_at, updated_at)
- `ticket_comments` (id, ticket_id, author_id, visibility, message, created_at)
- `ticket_events` (id, ticket_id, actor_id, event_type, metadata_json, created_at)
- `ticket_classifications` (id, ticket_id, model_name, category, priority, confidence, raw_response, created_at)

## API Scope (Minimum)

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/users` (admin)
- `POST /api/v1/tickets`
- `GET /api/v1/tickets`
- `GET /api/v1/tickets/{ticket_id}`
- `PATCH /api/v1/tickets/{ticket_id}`
- `PATCH /api/v1/tickets/{ticket_id}/assign`
- `POST /api/v1/tickets/{ticket_id}/comments`
- `POST /api/v1/tickets/{ticket_id}/classify` (manual retrigger)

## Docker Setup (PostgreSQL + Redis)

Create `docker-compose.yml`:

```yaml
version: "3.9"
services:
  postgres:
    image: postgres:16
    container_name: ticket_pg
    environment:
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: app_password
      POSTGRES_DB: ticket_db
    ports:
      - "5432:5432"
    volumes:
      - pg_data:/var/lib/postgresql/data

  redis:
    image: redis:7
    container_name: ticket_redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  pg_data:
  redis_data:
```

Run:

```bash
docker compose up -d
```

## Environment Variables

```env
APP_NAME=ai-ticket-management
APP_ENV=development
APP_PORT=8000

DATABASE_URL=postgresql+asyncpg://app_user:app_password@localhost:5432/ticket_db
REDIS_URL=redis://localhost:6379/0

JWT_SECRET_KEY=change_this_in_production
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

AI_PROVIDER=openai
AI_MODEL=gpt-4o-mini
AI_API_KEY=your_api_key

DEFAULT_TENANT_ID=public
```

## Local Development (FastAPI)

```bash
# 1) Create venv
python -m venv .venv

# 2) Activate (Windows PowerShell)
.venv\Scripts\Activate.ps1

# 3) Install deps
pip install -r requirements.txt

# 4) Start Docker services
docker compose up -d

# 5) Run migrations
alembic upgrade head

# 6) Start API
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Recommended Project Structure

```text
app/
  api/
    v1/
      routes/
  core/
    config.py
    security.py
  db/
    base.py
    session.py
    shard_router.py
  models/
  schemas/
  services/
    ai_classifier.py
    cache_service.py
  workers/
tests/
alembic/
docker-compose.yml
```

## Performance Targets (Initial)

- p95 API response (cached reads): < 120ms
- p95 ticket create (without AI completion): < 250ms
- Cache hit ratio on dashboard/list endpoints: > 80%
- AI classification performed asynchronously (not blocking request-response path)

## Submission Checklist

- [ ] GitHub repository link
- [ ] Live API/docs link (`/docs`)
- [ ] Live frontend link (if separate)
- [ ] Demo credentials for admin/agent/customer
- [ ] Short architecture note (why async + cache + shard-ready design)
- [ ] Updated resume + portfolio links

## Status

README is now aligned with:
- FastAPI
- asyncio async architecture
- Redis cache server
- PostgreSQL via Docker
- shard-ready, scalable design for 10M-user target

# AI-Powered Ticket Management System

A role-based customer support platform that uses AI to automatically classify support tickets from user-written descriptions.

This project is built as a submission for the **AI-First Software Engineer** assessment by IT Magnet.

## Core Features

### 1) User Management and Role-Based Access
- Secure authentication (login/register).
- Role-based authorization with at least:
  - `Admin`
  - `Support Agent`
  - `Customer`
- Admin can create, update, deactivate, and assign users.

### 2) Admin Portal
- Dashboard with ticket statistics (open, in-progress, resolved, high-priority).
- User management panel.
- Ticket management panel with filters and search.
- Assignment workflow (admin assigns tickets to agents).

### 3) AI Ticket Classification
- Automatically classifies ticket category from ticket description (example: Billing, Technical, Account, General).
- Suggests ticket priority (Low, Medium, High, Critical).
- Stores AI output for auditability and future model improvements.

### 4) Ticket Lifecycle Management
- Create ticket with title, description, and customer details.
- Track status (`Open`, `In Progress`, `Resolved`, `Closed`).
- Add internal notes and public replies.
- Maintain full activity timeline for each ticket.

### 5) Persistent Data Storage
- Persistent storage for:
  - Users
  - Customers
  - Tickets
  - Ticket comments/activity logs
- Database-backed architecture (SQL or NoSQL).

### 6) Search, Filter, and Reporting
- Filter tickets by status, category, priority, assignee, and date.
- Keyword search on ticket title/description.
- Basic reporting for operations visibility.

## Suggested Tech Stack (Customizable)

- **Frontend:** React / Next.js
- **Backend:** Node.js (Express/NestJS) or Python (FastAPI/Django)
- **Database:** PostgreSQL / MySQL / MongoDB
- **AI Model/API:** OpenAI, Gemini, or Hugging Face model
- **Auth:** JWT + refresh tokens (or session-based auth)
- **Deployment:** Vercel/Netlify (frontend), Render/Railway/Fly.io (backend + DB)

## High-Level Architecture

1. Customer submits a new ticket.
2. Backend saves ticket and sends description to AI classification service.
3. AI returns predicted category + priority.
4. Ticket is updated with AI metadata.
5. Admin/Agent manages ticket through dashboard until resolution.

## Example Data Model

- `users` (id, name, email, password_hash, role, status, created_at)
- `customers` (id, name, email, phone, company, created_at)
- `tickets` (id, customer_id, title, description, category, priority, status, assigned_to, created_at, updated_at)
- `ticket_comments` (id, ticket_id, author_id, type, message, created_at)
- `ticket_activity_logs` (id, ticket_id, action, actor_id, metadata, created_at)

## API Scope (Minimum)

- `POST /auth/register`
- `POST /auth/login`
- `GET /users` (admin only)
- `POST /tickets`
- `GET /tickets`
- `GET /tickets/:id`
- `PATCH /tickets/:id/status`
- `PATCH /tickets/:id/assign`
- `POST /tickets/:id/comments`

## Local Setup (Template)

```sh
# 1) Clone repository
git clone <your-repo-link>
cd AI-powered-ticket-management-

# 2) Install dependencies
# frontend
cd frontend && npm install
# backend
cd ../backend && npm install

# 3) Configure environment variables
# create .env files for frontend/backend

# 4) Run database migrations / seed
# npm run migrate
# npm run seed

# 5) Start development servers
# backend
npm run dev
# frontend (new terminal)
cd ../frontend && npm run dev
```

## Environment Variables (Example)

```env
# Backend
PORT=5000
DATABASE_URL=your_database_connection_string
JWT_SECRET=your_jwt_secret
AI_API_KEY=your_ai_provider_key
AI_MODEL_NAME=your_model_name

# Frontend
NEXT_PUBLIC_API_BASE_URL=http://localhost:5000
```

## Deployment

- Frontend: `<your-frontend-url>`
- Backend API: `<your-backend-url>`
- Database: `<your-db-provider>`

## Demo Credentials (For Reviewers)

- Admin: `<admin-email>` / `<admin-password>`
- Agent: `<agent-email>` / `<agent-password>`
- Customer: `<customer-email>` / `<customer-password>`

## Project Submission Links

- GitHub Repository: `<github-repo-link>`
- Live Application: `<deployed-app-link>`
- Portfolio / Previous Projects: `<portfolio-or-project-links>`
- Updated Resume: `<resume-link-or-attachment-reference>`

## Innovation Ideas (Optional Enhancements)

- Auto-reply drafts generated by AI for agents.
- Sentiment analysis for escalation triggers.
- SLA breach prediction and alerting.
- Similar-ticket matching for faster resolution.

## Current Status

`README` initialized with complete project scope and submission-friendly structure.  
Implementation in progress.

# AI-Powered Ticket Management System

AI-first customer ticket management web application built for the **AI-First Software Engineer** assessment at **IT Magnet**.

## Overview

This project is a role-based ticket management platform where:
- Customers and agents can create and track tickets
- Admin users manage users, customers, and tickets
- AI classifies tickets from natural-language descriptions
- Data is persisted for users, customers, tickets, and classification history

---

## Core Features

### 1) User Management & Role-Based Access
- Authentication (signup/login/logout)
- Role support: `admin`, `agent`, `customer`
- Permission-based route and action control

### 2) Admin Portal
- Dashboard with ticket summary and status overview
- Manage users (create/update/disable)
- Manage customers
- Manage tickets (assign/reassign/update priority/status)

### 3) AI Ticket Classification
- AI model/classifier predicts:
  - category (e.g., billing, technical, account, feature request)
  - priority (low/medium/high/urgent)
  - sentiment (optional)
- Classification runs on ticket creation and can be re-run manually
- Prediction result is saved in the database

### 4) Persistent Storage
- Stores users, customers, tickets, comments, and AI predictions
- Designed with relational data model and audit fields

---

## Suggested Tech Stack

You can replace this with your preferred stack.

- **Frontend:** Next.js (React + TypeScript + Tailwind CSS)
- **Backend/API:** Node.js + Express (or Next.js API routes)
- **Database:** PostgreSQL + Prisma ORM
- **Auth:** JWT or NextAuth
- **AI Integration:** OpenAI / Gemini / local model endpoint
- **Deployment:** Vercel (frontend) + Render/Railway/Supabase (API + DB)

---

## High-Level Architecture

1. User submits a ticket from UI.
2. Backend validates input and stores ticket draft.
3. AI service classifies description and returns labels.
4. Backend saves AI output with ticket.
5. Admin/agent views and manages ticket lifecycle.

---

## Database Entities (Minimum)

- `User` (id, name, email, passwordHash, role, status, createdAt)
- `Customer` (id, name, email, phone, company, createdAt)
- `Ticket` (id, customerId, createdBy, title, description, status, priority, category, assignedTo, createdAt, updatedAt)
- `TicketComment` (id, ticketId, authorId, message, createdAt)
- `TicketClassification` (id, ticketId, model, category, priority, confidence, rawResponse, createdAt)

---

## API Scope (Example)

- `POST /auth/register`
- `POST /auth/login`
- `GET /users` (admin only)
- `POST /tickets`
- `GET /tickets`
- `GET /tickets/:id`
- `PATCH /tickets/:id`
- `POST /tickets/:id/classify`

---

## Setup (Local Development)

> Update commands if your final stack differs.

```sh
# 1) Clone
git clone <your-repo-url>
cd AI-powered-ticket-management-

# 2) Install dependencies
npm install

# 3) Create environment file
cp .env.example .env

# 4) Add required env vars
# DATABASE_URL=
# JWT_SECRET=
# OPENAI_API_KEY= (or your provider key)

# 5) Run database migration
npx prisma migrate dev

# 6) Seed sample data (optional)
npx prisma db seed

# 7) Start app
npm run dev
```

---

## Environment Variables (Example)

```env
DATABASE_URL=
JWT_SECRET=
AI_PROVIDER=openai
OPENAI_API_KEY=
APP_URL=http://localhost:3000
```

---

## Deployment Plan (Free Tier)

- Frontend: Vercel
- API/Backend: Render or Railway
- Database: Supabase PostgreSQL or Neon
- Store secrets in provider environment settings
- Add production URL and test all role flows

---

## Testing Checklist

- [ ] Authentication works for all roles
- [ ] Role-based access is enforced
- [ ] Ticket creation and updates persist in DB
- [ ] AI classification executes and stores results
- [ ] Admin can manage users and tickets
- [ ] Basic error handling and validation implemented

---

## Submission Checklist

Before sending to IT Magnet:

- [ ] Live deployed app URL
- [ ] GitHub source code repository link
- [ ] Portfolio/project links (if available)
- [ ] Updated resume
- [ ] Short note describing architecture and AI choice

---

## Demo Credentials (To Fill)

- Admin: `admin@example.com` / `********`
- Agent: `agent@example.com` / `********`
- Customer: `customer@example.com` / `********`

---

## Timeline

- Deadline: **Sunday, 12 April 2026, 11:59 PM**
- Recommended immediate next steps:
  1. Scaffold project structure
  2. Build auth + role system
  3. Implement ticket CRUD
  4. Add AI classification endpoint
  5. Deploy and submit links

---

## Author

**Candidate:** (Soykot Podder)  
**Role Applied:** AI Engineer 
**Company:** IT Magnet