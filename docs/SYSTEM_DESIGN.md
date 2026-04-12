# System design

This document describes **solution architecture** (C4-style views, dynamic sequences) and the **logical data model** for the AI-powered ticket + bus booking platform. Diagrams use [Mermaid](https://mermaid.js.org/) (render on GitHub or [mermaid.live](https://mermaid.live)).

**Code map:** HTTP routers live under `app/features/*` and mount at `/api/v1` via `app/api/v1/router.py`.

---

## Architecture & design

### Level 1 — System context

Actors, the solution boundary, data stores, and the optional external classifier.

```mermaid
flowchart TB
  subgraph actors["Actors"]
    C[Customer / passenger]
    S[Staff — agent or admin]
  end

  subgraph system["Software system — support tickets + bus booking"]
    SPA[Web client — React SPA]
    API[Backend — FastAPI ASGI]
    SPA <-->|HTTPS JSON| API
  end

  subgraph stores["Managed data stores"]
    PG[(PostgreSQL)]
    RD[(Redis)]
  end

  OAI[OpenAI — external SaaS]

  C --> SPA
  S --> SPA
  API --> PG
  API --> RD
  API -.->|optional| OAI

  style system fill:#fff8e1,stroke:#f57c00,stroke-width:2px
  style actors fill:#e3f2fd,stroke:#1565c0
  style stores fill:#e8f5e9,stroke:#2e7d32
  style OAI fill:#eceff1,stroke:#546e7a
```

### Level 2 — Container diagram

Deployable units and integration protocols (C4 *containers*).

```mermaid
flowchart LR
  subgraph client_zone["Client — browser"]
    FE["Web SPA · React TS Vite"]
  end

  subgraph app_zone["Application server"]
    BE["REST API · FastAPI Uvicorn · JWT CORS"]
  end

  subgraph data_zone["Infrastructure"]
    DB[("PostgreSQL · SoR")]
    CACHE[("Redis · cache + keys")]
  end

  EXT["OpenAI HTTPS API"]

  FE <-->|REST JSON /api/v1| BE
  BE -->|async SQL| DB
  BE -->|TCP| CACHE
  BE -.->|optional| EXT

  style FE fill:#bbdefb,stroke:#0d47a1
  style BE fill:#ffe0b2,stroke:#e65100
  style DB fill:#c8e6c9,stroke:#1b5e20
  style CACHE fill:#f8bbd0,stroke:#880e4f
  style EXT fill:#cfd8dc,stroke:#37474f
```

### Level 3 — Component diagram (API interior)

Feature boundaries under `app/features/*`, mounted via `app/api/v1/router.py`.

```mermaid
flowchart TB
  GW[API router /api/v1]

  subgraph identity["Identity & assets"]
    AUTH[auth]
    USR[users]
    MED[media]
  end

  subgraph support["Support & AI"]
    TIX[tickets]
    ASST[assistant]
  end

  subgraph transport["Transport"]
    TPUB[transport public]
    TADM[transport admin]
  end

  subgraph operations["Operations"]
    ADM[admin]
  end

  subgraph infra["Shared services"]
    ORM[SQLAlchemy async]
    RED[Redis helpers]
    LLM[AI + httpx]
  end

  GW --> AUTH
  GW --> USR
  GW --> MED
  GW --> TIX
  GW --> ASST
  GW --> TPUB
  GW --> TADM
  GW --> ADM

  AUTH --> ORM
  USR --> ORM
  MED --> ORM
  TIX --> ORM
  TIX --> RED
  TIX --> LLM
  ASST --> ORM
  ASST --> LLM
  TPUB --> ORM
  TPUB --> RED
  TADM --> ORM
  ADM --> ORM

  style GW fill:#eceff1,stroke:#455a64
  style identity fill:#e3f2fd,stroke:#1565c0
  style support fill:#fff3e0,stroke:#ef6c00
  style transport fill:#e8f5e9,stroke:#2e7d32
  style operations fill:#f3e5f5,stroke:#6a1b9a
  style infra fill:#fafafa,stroke:#9e9e9e
```

### Dynamic view — Create support ticket (with AI)

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant SPA as Web SPA
  participant API as POST /tickets
  participant CLS as classify_support_ticket
  participant OAI as OpenAI
  participant DB as PostgreSQL

  U->>SPA: Submit ticket
  SPA->>API: JWT + payload
  API->>CLS: title + description + context
  alt API key configured
    CLS->>OAI: chat completions JSON
    OAI-->>CLS: structured classification
  else no key or error
    CLS-->>CLS: keyword fallback
  end
  CLS-->>API: TicketAIClassification
  API->>DB: INSERT tickets incl. AI columns
  DB-->>API: persisted row
  API-->>SPA: 201 TicketOut
  SPA-->>U: confirmation
```

### Dynamic view — Concurrent booking, same seat

```mermaid
sequenceDiagram
  autonumber
  participant A as Client A
  participant B as Client B
  participant API as create_booking
  participant DB as PostgreSQL

  A->>API: Book seat 12
  B->>API: Book seat 12
  API->>DB: Txn A: FOR UPDATE seat 12
  DB-->>API: locked row available
  API->>DB: Txn B: FOR UPDATE seat 12
  Note over API,DB: B waits on row lock
  API->>DB: Txn A: UPDATE booked COMMIT
  DB-->>API: B acquires lock
  API->>DB: Txn B: read status booked
  API-->>B: 400 seat not available
```

---

## Logical data model

Physical schema is created at **startup** (`Base.metadata.create_all` plus patches in `app/db/ensure_schema.py`).

### Entity–relationship (core keys & AI fields)

```mermaid
erDiagram
  users ||--o| agent_profiles : extends
  users ||--o{ tickets : creates
  users ||--o{ transport_bookings : owns
  users ||--o{ agent_commission_payout_requests : agent
  routes ||--o{ trips : scheduled_on
  buses ||--o{ trips : uses
  trips ||--o{ trip_seats : seat_rows
  trips ||--o{ transport_bookings : sold_for
  transport_bookings ||--o{ booking_lines : contains
  trip_seats ||--o{ booking_lines : reserved_by

  users {
    int id PK
    string email UK
    string role
    string hashed_password
    string avatar_url
  }

  agent_profiles {
    int user_id PK
    string national_id
    string profile_image_url
  }

  tickets {
    int id PK
    int created_by FK
    int assigned_to FK
    string status
    string priority
    string category
    string ai_sentiment
    string routing_department
    float ai_confidence
    string ai_model_used
  }

  routes {
    int id PK
    string origin
    string destination
  }

  buses {
    int id PK
    string bus_type
    int total_seats
  }

  trips {
    int id PK
    int route_id FK
    int bus_id FK
    datetime departs_at
  }

  trip_seats {
    int id PK
    int trip_id FK
    int seat_number
    string status
  }

  transport_bookings {
    int id PK
    string ticket_code UK
    int trip_id FK
    int user_id FK
    string payment_status
  }

  booking_lines {
    int id PK
    int booking_id FK
    int trip_seat_id FK
    int seat_number
    string passenger_name
  }

  agent_commission_payout_requests {
    int id PK
    int agent_user_id FK
    string status
  }
```

JSON columns (`tickets.ai_labels`, `tickets.ai_entities`, `routes.stops`, …) are omitted in the diagram for clarity; see the table inventory below.

### Table inventory

| Table | Domain | Notes |
|--------|--------|--------|
| `users` | Identity | Auth, `role`, optional `avatar_url` |
| `agent_profiles` | Staff | 1:1 KYC extension on `users` |
| `tickets` | Support | Workflow + **AI** JSON/string metadata |
| `routes` | Transport | Origin/destination + JSONB `stops` |
| `buses` | Transport | Fleet + seat template |
| `trips` | Transport | Scheduled departure + price |
| `trip_seats` | Transport | **`UNIQUE (trip_id, seat_number)`**, lifecycle `status` |
| `transport_bookings` | Transport | Sale header; `sold_by_user_id` for counter |
| `booking_lines` | Transport | Passenger per seat; **FK `trip_seat_id`** |
| `agent_commission_payout_requests` | Finance | Agent payout workflow |

### Referential integrity (summary)

| Relationship | Rule |
|--------------|------|
| `tickets` → `users` | `created_by` required; `assigned_to` optional |
| `agent_profiles` → `users` | PK = `user_id` (0..1 profile per user) |
| `trips` → `routes`, `buses` | Every trip is one route + one bus at a time |
| `trip_seats` → `trips` | One inventory row per physical seat index |
| `booking_lines` → `trip_seats` | Each line pins exactly one seat row for the sale |
| `transport_bookings` → `users` | Owner; optional second user ref for counter agent |

### Concurrency invariant

`create_booking` selects target `trip_seats` with **`SELECT … FOR UPDATE`**, verifies `available`, writes `booking_lines`, updates seat to `booked`, and **commits**. A second transaction blocks on the lock, then observes `booked` and returns a deterministic business error.
