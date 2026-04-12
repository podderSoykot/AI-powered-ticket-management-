"""Natural-language bus query parsing (no DB)."""

from datetime import date

from app.features.assistant.travel_advice import detect_weather_timing_intent
from app.features.assistant.travel_nl import (
    parse_natural_bus_query,
    should_run_live_bus_search,
)
from app.features.transport.service import route_path_matches


def test_parse_faridpur_to_madhukhali_with_buses_keyword():
    q = "i wanted to go faridpur to madhukhali provide me the available buses list"
    p = parse_natural_bus_query(q)
    assert p is not None
    assert p.frm == "Faridpur"
    assert p.to == "Madhukhali"
    assert should_run_live_bus_search(q) is True


def test_parse_from_dhaka_iso_date():
    q = "Please show buses from Dhaka to Magura on 2026-04-11"
    p = parse_natural_bus_query(q)
    assert p is not None
    assert p.frm == "Dhaka"
    assert p.to == "Magura"
    assert p.on_date == date(2026, 4, 11)
    assert p.date_explicit is True


def test_parse_tomorrow():
    q = "any trips Jessore to Dhaka tomorrow?"
    p = parse_natural_bus_query(q)
    assert p is not None
    assert p.frm == "Jessore"
    assert p.to == "Dhaka"
    assert p.date_explicit is True


def test_no_parse_without_route_signal():
    q = "I want a refund for my ticket"
    assert parse_natural_bus_query(q) is None


def test_route_path_matches_chitagong_typo_to_chattogram():
    path = ["Dhaka", "Comilla", "Chattogram"]
    assert route_path_matches(path, "Dhaka", "Chitagong") is True
    assert route_path_matches(path, "dhaka", "chittagong") is True


def test_route_path_matches_jashore_typo():
    path = ["Jessore", "Khulna"]
    assert route_path_matches(path, "Jashore", "Khulna") is True


def test_detect_weather_timing_intent():
    assert detect_weather_timing_intent("provide a good time to go when weather is good") is True
    assert detect_weather_timing_intent("best time to travel by bus tomorrow") is True
    assert detect_weather_timing_intent("I need a refund") is False
