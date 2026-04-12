"""Support assistant API (NLP + chat; optional OpenAI when configured)."""

import uuid


def test_assistant_analyze_text_public(client):
    r = client.post(
        "/api/v1/assistant/analyze-text",
        json={
            "text": (
                "My bus was 3 hours late Dhaka to Jessore on 2026-04-01 "
                "and AC did not work. I want compensation."
            ),
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "analysis" in body
    a = body["analysis"]
    assert a["primary_category"]
    assert a["priority"] in ("low", "medium", "high", "critical")
    assert isinstance(a["labels"], list)
    assert isinstance(a["intents_detected"], list)
    assert isinstance(a["suggested_actions"], list)
    assert body.get("summary_for_user")


def test_assistant_chat_weather_timing_returns_advice_cards(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "What is a good time to take the bus when the weather is nice?",
                },
            ],
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    cards = body.get("travel_advice_cards")
    assert cards and len(cards) >= 2
    kinds = {c["kind"] for c in cards}
    assert "weather" in kinds and "timing" in kinds
    assert "weather_timing_advice" in body["analysis"]["intents_detected"]
    assert "Travel timing" in body["reply"] or "forecast" in body["reply"].lower()


def test_assistant_chat_greeting_uses_chitchat_fast_path(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={"messages": [{"role": "user", "content": "Good morning!"}]},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "Hello" in body["reply"] or "hello" in body["reply"].lower()
    assert body["analysis"]["model_used"] == "assistant:chitchat-v1"
    assert "smalltalk_greeting" in body["analysis"]["intents_detected"]


def test_assistant_chat_thanks_uses_chitchat(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={"messages": [{"role": "user", "content": "Thank you!"}]},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "welcome" in body["reply"].lower()
    assert body["analysis"]["model_used"] == "assistant:chitchat-v1"


def test_assistant_chat_nl_bus_query_returns_parsed_search(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "I wanted to go from Dhaka to Magura on 2026-04-11, "
                        "please give me the available buses list"
                    ),
                },
            ],
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    ps = body.get("parsed_bus_search")
    assert ps is not None
    assert ps["origin"].lower() == "dhaka"
    assert ps["destination"].lower() == "magura"
    assert ps["date"] == "2026-04-11"
    assert "bus_schedule_lookup" in body["analysis"]["intents_detected"]
    trips = body.get("bus_trips")
    assert isinstance(trips, list)


def test_assistant_chat_unauthenticated(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={
            "messages": [
                {"role": "user", "content": "I was double charged on my card for the same ticket."},
            ],
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("reply")
    assert body.get("analysis", {}).get("primary_category")
    assert body.get("draft_ticket_title")
    assert body.get("draft_ticket_description")


def test_assistant_chat_ticket_id_requires_auth(client):
    r = client.post(
        "/api/v1/assistant/chat",
        json={
            "messages": [{"role": "user", "content": "What is the status?"}],
            "ticket_id": 1,
        },
    )
    assert r.status_code == 401


def test_assistant_chat_ticket_wrong_owner_403(client):
    email_a = f"asst_a_{uuid.uuid4().hex[:8]}@example.com"
    reg_a = client.post(
        "/api/v1/auth/register",
        json={"email": email_a, "full_name": "Owner", "password": "testpass123"},
    )
    assert reg_a.status_code == 200, reg_a.text
    tok_a = reg_a.json()["access_token"]
    t = client.post(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "title": "Late bus complaint",
            "description": "Bus was late by two hours from Dhaka to Faridpur",
        },
    )
    assert t.status_code == 200, t.text
    tid = t.json()["id"]

    email_b = f"asst_b_{uuid.uuid4().hex[:8]}@example.com"
    reg_b = client.post(
        "/api/v1/auth/register",
        json={"email": email_b, "full_name": "Other", "password": "testpass123"},
    )
    assert reg_b.status_code == 200, reg_b.text
    tok_b = reg_b.json()["access_token"]

    r = client.post(
        "/api/v1/assistant/chat",
        headers={"Authorization": f"Bearer {tok_b}"},
        json={
            "messages": [{"role": "user", "content": "help"}],
            "ticket_id": tid,
        },
    )
    assert r.status_code == 403


def test_assistant_chat_with_owned_ticket(client):
    email = f"asst_c_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Self", "password": "testpass123"},
    )
    assert reg.status_code == 200, reg.text
    tok = reg.json()["access_token"]
    t = client.post(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {tok}"},
        json={"title": "Seat broken issue", "description": "Seat 12 was broken on Hanif bus"},
    )
    assert t.status_code == 200, t.text
    tid = t.json()["id"]

    r = client.post(
        "/api/v1/assistant/chat",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "messages": [{"role": "user", "content": "Any update on my seat complaint?"}],
            "ticket_id": tid,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["reply"]) > 10
    assert body["analysis"]["primary_category"]
