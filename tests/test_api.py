"""HTTP API smoke tests (requires Postgres + Redis like local dev)."""

import uuid


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body.get("status") == "ok"
    assert "service" in body


def test_root_redirects_to_docs(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 307
    assert "/docs" in (r.headers.get("location") or "")


def test_openapi_available(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "openapi" in r.json()


def test_transport_search_requires_all_query_params(client):
    r = client.get("/api/v1/transport/trips/search", params={"from": "Dhaka"})
    assert r.status_code == 422


def test_transport_search_accepts_iso_date(client):
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Magura", "date": "2026-04-11"},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_transport_search_dhaka_joshore_iso_date(client):
    """Joshore is a synonym for Jessore on the same route (API must return 200, list body)."""
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Joshore", "date": "2026-04-11"},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_transport_search_each_trip_includes_path(client):
    """Regression: list items must include ordered ``path`` for the UI and bookings."""
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Magura", "date": "2026-04-11"},
    )
    assert r.status_code == 200
    rows = r.json()
    assert isinstance(rows, list)
    for row in rows:
        assert isinstance(row, dict)
        assert "path" in row
        assert isinstance(row["path"], list)
        assert len(row["path"]) >= 2


def test_transport_search_accepts_slash_date(client):
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Magura", "date": "4/11/26"},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_transport_search_accepts_month_day_slashes_with_zeros(client):
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Joshore", "date": "04/11/2026"},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_transport_search_invalid_date(client):
    r = client.get(
        "/api/v1/transport/trips/search",
        params={"from": "Dhaka", "to": "Magura", "date": "not-a-date"},
    )
    assert r.status_code == 422


def test_admin_patch_trip_updates_schedule(client, admin_auth_headers):
    """PATCH /admin/transport/trips/{id} updates departs_at, arrives_at, ticket_price."""
    create = client.post(
        "/api/v1/admin/transport/buses",
        headers=admin_auth_headers,
        json={
            "name": "Pytest Schedule Bus",
            "bus_number": "PY-SCH-1",
            "license_number": "PY-LIC-SCH",
            "bus_type": "non_ac",
            "origin": "Dhaka",
            "destination": "PytestTown",
            "stops": [],
            "departs_at": "2026-07-01T09:00:00",
            "arrives_at": "2026-07-01T15:00:00",
            "ticket_price": 400,
        },
    )
    assert create.status_code == 200, create.text
    trip_id = create.json()["trip"]["id"]

    patch = client.patch(
        f"/api/v1/admin/transport/trips/{trip_id}",
        headers=admin_auth_headers,
        json={
            "departs_at": "2026-07-02T11:30:00",
            "arrives_at": "2026-07-02T20:00:00",
            "ticket_price": 550,
        },
    )
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["id"] == trip_id
    assert "2026-07-02" in body["departs_at"]
    assert "2026-07-02" in body["arrives_at"]
    assert float(str(body["ticket_price"]).replace(",", "")) == 550.0


def test_admin_patch_trip_rejects_arrival_before_departure(client, admin_auth_headers):
    create = client.post(
        "/api/v1/admin/transport/buses",
        headers=admin_auth_headers,
        json={
            "name": "Pytest Order Bus",
            "bus_number": "PY-ORD-1",
            "license_number": "PY-LIC-ORD",
            "bus_type": "non_ac",
            "origin": "A",
            "destination": "B",
            "stops": [],
            "departs_at": "2026-08-01T10:00:00",
            "arrives_at": "2026-08-01T18:00:00",
            "ticket_price": 100,
        },
    )
    assert create.status_code == 200, create.text
    trip_id = create.json()["trip"]["id"]

    bad = client.patch(
        f"/api/v1/admin/transport/trips/{trip_id}",
        headers=admin_auth_headers,
        json={
            "departs_at": "2026-08-10T20:00:00",
            "arrives_at": "2026-08-10T08:00:00",
        },
    )
    assert bad.status_code == 400
    assert "Arrival" in (bad.json().get("detail") or "")


def test_auth_register_and_login(client):
    email = f"pytest_{uuid.uuid4().hex[:12]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Pytest User",
            "password": "testpass123",
        },
    )
    assert reg.status_code == 200, reg.text
    assert "access_token" in reg.json()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "testpass123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["role"] == "customer"


def test_staff_login_rejects_customer(client):
    email = f"pytest_staff_{uuid.uuid4().hex[:12]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Customer Only",
            "password": "testpass123",
        },
    )
    assert reg.status_code == 200

    staff = client.post(
        "/api/v1/auth/staff/login",
        json={"email": email, "password": "testpass123"},
    )
    assert staff.status_code == 403
