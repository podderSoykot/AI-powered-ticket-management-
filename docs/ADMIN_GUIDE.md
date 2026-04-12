# Admin guide

This guide is for users with the **admin** role on the **BusTickets** app. Admins manage transport data, transport bookings, commission payout requests, and the user directory. All admin UI routes live under **`/admin`**.

---

## 1. Accessing admin

1. Sign in with an account whose **role** is `admin`.  
2. Click **Admin** in the top navigation (only visible to admins).  
3. You land on the **Operations dashboard** (`/admin`).

If you need a first admin in development, set `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` in `.env` (see `.env.example`) and restart the API so the bootstrap job can create or sync that user.

---

## 2. Operations dashboard (`/admin`)

The dashboard shows aggregated **counts** (not live drill-down lists):

- Support **tickets** (totals, open, high priority) and simple **AI insight** breakdowns by department and sentiment when data exists.  
- **Users** by role (admin, agent, customer).  
- **Transport:** buses, routes, trips, upcoming trips, booking counts, revenue (BDT), bookings in the last 7 days.

Use the in-page links to jump to **Buses**, **Routes**, **Trips**, **Bookings**, **Commission payouts**, and **Users**.

---

## 3. Buses (`/admin/buses`)

- **List** buses (pagination with limit/offset).  
- **Create** a bus with schedule: bus details + route + first trip (departure/arrival times, price).  
- **Edit** a bus (name, numbers, type, etc.). Constraints apply when trips still reference the bus (e.g. changing bus type may be blocked).  
- **Delete** when allowed (no blocking references).

Creating or updating buses may **invalidate** cached trip search data so passengers see fresh results.

---

## 4. Routes (`/admin/routes`)

- **List** routes (origin, destination, intermediate stops as JSON).  
- **Create** a new route.  
- **Delete** a route when no trips depend on it.

Routes define the ordered path used for passenger search and segment boarding/alighting.

---

## 5. Trips (`/admin/trips`)

- **List** trips with availability-style fields.  
- **Create** trips (link bus + route + times + price).  
- **Edit** schedule or price on an existing trip.  
- **Delete** trips when policy allows.

Trip changes affect search results and seat maps; cache invalidation runs where implemented.

---

## 6. Transport bookings (`/admin/bookings`)

- View **all transport bookings** with filters (e.g. payment status when exposed by the API).  
- Inspect booking + trip context for operations.  
- **Update payment status** when your workflow requires marking a booking paid or similar (use the actions provided on the page).

This is **bus bookings**, not the separate **support tickets** table used for customer service issues (those appear in dashboard stats and are handled via the tickets API / assistant flows).

---

## 7. Commission payout requests (`/admin/commission-payouts`)

Agents earn commission on certain counter sales. They submit **payout requests** from their account page.

- **List** pending and resolved requests.  
- **Approve / reject** (or mark paid) according to the UI actions wired to the API.

---

## 8. Users (`/admin/users`)

- **List** users with optional **role filter**.  
- **Create staff** (agent or admin) with the staff-creation flow.  
- **Change role** for a user.  
- **Update** profile fields where supported.  
- **Delete** users who have **no** bookings or tickets (the UI warns if deletion is blocked).

You can upload **agent profile photos** where the admin upload endpoint is linked from staff workflows (see app routes for agent photo uploads).

---

## 9. Agent desk (not only admin)

**Agent desk** (`/agent/desk`) and **Account** (`/agent/account`) are available to **agent** and **admin**. Agents use the desk for walk-in / counter bookings and cash confirmation; admins can use the same tools for support.

---

## 10. Performance and operations tips

- **Redis:** trip search uses Redis when reachable; configure `REDIS_URL` and optional timeouts in `.env` so slow Redis does not block the API.  
- **Database:** keep Postgres close to the API region to avoid high latency on admin lists and dashboards.  
- **OpenAI:** optional `OPENAI_API_KEY` improves ticket classification and assistant quality; without it, rule-based fallbacks apply.

---

## 11. API and debugging

- Interactive docs: **`GET /docs`** on the API host.  
- Admin routes are under **`/api/v1/admin/...`** and require a JWT for a user with role `admin` (see OpenAPI for each dependency).

For deployment (CORS, `VITE_API_BASE`, Docker), see the main [README](../README.md).
