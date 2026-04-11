"""Tests for support-ticket AI classification (keyword fallback and API persistence)."""

import asyncio
import uuid

from app.features.ai.schemas import TicketAIClassification
from app.features.ai.service import classify_support_ticket


def _run(coro):
    return asyncio.run(coro)


def test_keyword_classifier_multi_label_delay_and_ac():
    out = _run(
        classify_support_ticket(
            title="Bad trip",
            description="The bus was late by two hours and the AC was not working at all.",
        )
    )
    assert isinstance(out, TicketAIClassification)
    flat = out.labels_as_strings()
    assert any("delay" in x or "service_issues" in x for x in flat)
    assert any("ac" in x.lower() or "equipment" in x for x in flat)
    assert out.priority in ("high", "critical", "medium")
    assert out.sentiment in ("frustrated", "neutral", "satisfied")
    assert out.department in (
        "operations",
        "maintenance",
        "finance",
        "customer_experience",
        "general",
    )


def test_keyword_classifier_payment_routes_finance():
    out = _run(
        classify_support_ticket(
            title="Refund",
            description="My bkash payment failed twice and I was charged double for the same seats.",
        )
    )
    assert out.department == "finance" or any("billing" in lb.category for lb in out.labels)
    assert out.priority in ("high", "critical", "medium")


def test_keyword_merges_form_route_hints():
    out = _run(
        classify_support_ticket(
            title="Question",
            description="Just checking my booking details are correct.",
            form_bus_operator="Green Line",
            form_from="Dhaka",
            form_to="Jessore",
            form_journey_date="2026-05-01",
        )
    )
    assert out.extracted.bus_name == "Green Line"
    assert out.extracted.route_label and "Dhaka" in out.extracted.route_label
    assert "Jessore" in (out.extracted.route_label or "")
    assert out.extracted.travel_date == "2026-05-01"


def test_from_llm_dict_parses_openai_style_payload():
    raw = {
        "primary_category": "service_issues",
        "labels": [
            {"category": "service_issues", "subcategory": "delay"},
            {"category": "equipment", "subcategory": "ac_failure"},
        ],
        "priority": "high",
        "sentiment": "frustrated",
        "department": "operations",
        "confidence": 0.88,
        "extracted": {"bus_name": "TestBus", "route_label": "A → B", "travel_date": "2026-04-11"},
    }
    out = TicketAIClassification.from_llm_dict(raw)
    assert out.primary_category == "service_issues"
    assert len(out.labels) == 2
    assert out.priority == "high"
    assert out.sentiment == "frustrated"
    assert out.department == "operations"
    assert out.extracted.bus_name == "TestBus"


def test_create_support_ticket_persists_ai_fields(client):
    email = f"ai_ticket_{uuid.uuid4().hex[:10]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "AI Tester", "password": "testpass123"},
    )
    assert reg.status_code == 200, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    body = {
        "title": "Terrible delay",
        "description": "The bus was extremely late and the driver was rude to passengers.",
    }
    r = client.post("/api/v1/tickets", headers=headers, json=body)
    assert r.status_code == 200, r.text
    ticket = r.json()
    assert ticket["id"] >= 1
    assert ticket["category"]  # primary category from AI
    assert ticket["priority"] in ("low", "medium", "high", "critical")
    assert "ai_labels" in ticket
    assert isinstance(ticket["ai_labels"], list)
    assert len(ticket["ai_labels"]) >= 1
    assert ticket["ai_sentiment"] in ("frustrated", "neutral", "satisfied")
    assert ticket["routing_department"] in (
        "operations",
        "maintenance",
        "finance",
        "customer_experience",
        "general",
    )
    assert ticket["ai_entities"] is None or isinstance(ticket["ai_entities"], dict)
    assert ticket.get("ai_confidence") is None or isinstance(ticket["ai_confidence"], (int, float))
    assert ticket.get("ai_model_used")


def test_admin_dashboard_includes_ticket_insights(client, admin_auth_headers):
    r = client.get("/api/v1/admin/dashboard", headers=admin_auth_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "ticket_insights" in data
    assert "by_department" in data["ticket_insights"]
    assert "by_sentiment" in data["ticket_insights"]
    assert isinstance(data["ticket_insights"]["by_department"], dict)
    assert isinstance(data["ticket_insights"]["by_sentiment"], dict)
