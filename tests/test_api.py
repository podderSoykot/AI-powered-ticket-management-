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


def test_admin_create_agent_requires_profile(client, admin_auth_headers):
    r = client.post(
        "/api/v1/admin/users/staff",
        headers=admin_auth_headers,
        json={
            "email": f"agent_no_prof_{uuid.uuid4().hex[:8]}@example.com",
            "full_name": "X",
            "password": "longpass12",
            "role": "agent",
        },
    )
    assert r.status_code == 422


def test_admin_create_agent_with_profile(client, admin_auth_headers):
    email = f"agent_ok_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/v1/admin/users/staff",
        headers=admin_auth_headers,
        json={
            "email": email,
            "full_name": "Counter Agent",
            "password": "longpass12",
            "role": "agent",
            "agent_profile": {
                "profile_image_url": "https://example.com/photo.jpg",
                "national_id": "1234567890",
                "date_of_birth": "1995-06-01",
                "voter_id": "VOTER-001",
                "area": "Dhanmondi",
                "thana": "Dhanmondi",
                "post_office": "Dhaka-1209",
                "mobile_number": "01711223344",
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["role"] == "agent"
    assert body["agent_profile"]["national_id"] == "1234567890"
    assert body["agent_profile"]["mobile_number"] == "01711223344"


def test_admin_upload_agent_photo_png(client, admin_auth_headers):
    png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
    r = client.post(
        "/api/v1/admin/uploads/agent-photo",
        headers=admin_auth_headers,
        files={"file": ("probe.png", png_header, "image/png")},
    )
    assert r.status_code == 200, r.text
    url = r.json()["profile_image_url"]
    assert url.startswith("/api/v1/media/agent-photos/")
    get_r = client.get(url)
    assert get_r.status_code == 200


def test_upload_agent_photo_requires_admin(client):
    png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 30
    r = client.post(
        "/api/v1/admin/uploads/agent-photo",
        files={"file": ("a.png", png_header, "image/png")},
    )
    assert r.status_code in (401, 403)


def test_admin_patch_user_email(client, admin_auth_headers):
    email = f"patchu_{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Py", "password": "testpass123"},
    )
    assert r.status_code == 200
    tok = r.json()["access_token"]
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok}"})
    uid = me.json()["id"]
    new_email = f"patched_{uuid.uuid4().hex[:8]}@example.com"
    p = client.patch(
        f"/api/v1/admin/users/{uid}",
        headers=admin_auth_headers,
        json={"email": new_email},
    )
    assert p.status_code == 200, p.text
    assert p.json()["email"] == new_email


def test_admin_patch_user_empty_body_422(client, admin_auth_headers):
    me = client.get("/api/v1/users/me", headers=admin_auth_headers)
    assert me.status_code == 200
    uid = me.json()["id"]
    p = client.patch(
        f"/api/v1/admin/users/{uid}",
        headers=admin_auth_headers,
        json={},
    )
    assert p.status_code == 422


def test_admin_delete_customer_without_bookings(client, admin_auth_headers):
    email = f"delcust_{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Del", "password": "testpass123"},
    )
    assert r.status_code == 200
    tok = r.json()["access_token"]
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok}"})
    uid = me.json()["id"]
    d = client.delete(f"/api/v1/admin/users/{uid}", headers=admin_auth_headers)
    assert d.status_code == 204, d.text


def test_admin_cannot_delete_self(client, admin_auth_headers):
    me = client.get("/api/v1/users/me", headers=admin_auth_headers)
    assert me.status_code == 200
    uid = me.json()["id"]
    d = client.delete(f"/api/v1/admin/users/{uid}", headers=admin_auth_headers)
    assert d.status_code == 400


def test_admin_cannot_promote_customer_to_agent_via_role_patch(client, admin_auth_headers):
    email = f"cust_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Passenger", "password": "testpass123"},
    )
    assert reg.status_code == 200
    tok = reg.json()["access_token"]
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200
    user_id = me.json()["id"]
    patch = client.patch(
        f"/api/v1/admin/users/{user_id}/role",
        headers=admin_auth_headers,
        json={"role": "agent"},
    )
    assert patch.status_code == 400


def test_agent_commission_account_requires_auth(client):
    r = client.get("/api/v1/transport/agent/commission-account")
    assert r.status_code == 401


def test_admin_commission_payout_list_requires_admin(client):
    r = client.get("/api/v1/admin/transport/commission-payout-requests")
    assert r.status_code == 401


def test_agent_commission_account_zeros_for_new_agent(client, admin_auth_headers):
    email = f"agent_acc_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/v1/admin/users/staff",
        headers=admin_auth_headers,
        json={
            "email": email,
            "full_name": "Account Agent",
            "password": "longpass12",
            "role": "agent",
            "agent_profile": {
                "profile_image_url": "https://example.com/photo.jpg",
                "national_id": "1234567890",
                "date_of_birth": "1995-06-01",
                "voter_id": "VOTER-001",
                "area": "Dhanmondi",
                "thana": "Dhanmondi",
                "post_office": "Dhaka-1209",
                "mobile_number": "01711223344",
            },
        },
    )
    assert r.status_code == 200, r.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "longpass12"},
    )
    assert login.status_code == 200, login.text
    tok = login.json()["access_token"]
    acc = client.get(
        "/api/v1/transport/agent/commission-account",
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert acc.status_code == 200, acc.text
    body = acc.json()
    assert float(body["total_earned_bdt"]) == 0.0
    assert float(body["reserved_bdt"]) == 0.0
    assert float(body["available_bdt"]) == 0.0
    assert body["requests"] == []


def test_patch_me_updates_display_name(client):
    email = f"prof_{uuid.uuid4().hex[:10]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Original Name", "password": "testpass123"},
    )
    assert reg.status_code == 200, reg.text
    tok = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}
    p = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"full_name": "Updated Passenger"},
    )
    assert p.status_code == 200, p.text
    assert p.json()["full_name"] == "Updated Passenger"
    me = client.get("/api/v1/users/me", headers=headers)
    assert me.json()["full_name"] == "Updated Passenger"
