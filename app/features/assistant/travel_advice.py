"""
Weather- and timing-oriented travel hints (no live weather API — advises on patterns + forecasts).
"""

from __future__ import annotations

import re

from app.features.assistant.schemas import TravelAdviceCard

_WEATHER = re.compile(
    r"\b(weather|forecast|rain|rainy|raining|pour|sunny|sunshine|clear\s*sky|cloudy|overcast|"
    r"storm|thunder|lightning|monsoon|humid|humidity|fog|mist|heat|hot\s*day|temperature|"
    r"good\s*time|best\s*time|when\s*to\s*go|when\s*should\s*i|comfortable|pleasant|"
    r"safe\s*to\s*travel|nice\s*day|bad\s*weather)\b",
    re.I,
)
_TIMING = re.compile(
    r"\b(morning|afternoon|evening|night|overnight|timing|what\s*time|which\s*time|"
    r"departure\s*time|leave\s*at|bus\s*time|schedule)\b",
    re.I,
)
_TRAVEL_VERB = re.compile(r"\b(go|travel|trip|journey|ride|bus|buses|leave)\b", re.I)


def detect_weather_timing_intent(text: str) -> bool:
    """True when the user is asking about weather and/or a good time to travel by bus."""
    t = (text or "").strip()
    if not t:
        return False
    if _WEATHER.search(t):
        return True
    if _TIMING.search(t) and _TRAVEL_VERB.search(t):
        return True
    return False


def build_travel_advice_cards(
    *,
    origin: str | None,
    destination: str | None,
    trips_found: int | None,
) -> list[TravelAdviceCard]:
    """Structured tips for UI + markdown prefix in chat."""
    route = None
    if origin and destination:
        route = f"{origin} → {destination}"

    cards: list[TravelAdviceCard] = [
        TravelAdviceCard(
            kind="weather",
            title="Check the forecast for your travel day",
            body=(
                "Use a trusted local or global forecast (e.g. national met service or a major weather app) "
                "for **your origin and destination** on the day you plan to leave. "
                "We do not stream live weather here — conditions change quickly during monsoon."
            ),
            icon="⛅",
        ),
        TravelAdviceCard(
            kind="timing",
            title="Bus timing that usually works well",
            body=(
                "**Early-morning** departures are often cooler and roads can be calmer before peak traffic. "
                "In **monsoon** (roughly Jun–Sep), allow extra time, watch for waterlogging on rural segments, "
                "and consider **AC coaches** for long rides in heat. "
                "**Night services** can be fine on major routes, but pick reputable operators if you are less familiar with the line."
            ),
            icon="🕐",
        ),
    ]

    if trips_found is not None and trips_found > 0:
        cards.append(
            TravelAdviceCard(
                kind="pick_trip",
                title="Choosing among departures below",
                body=(
                    f"There are **{trips_found}** trip(s) listed for your search"
                    + (f" on **{route}**" if route else "")
                    + ". Prefer a slot that fits a **dry, daylight** window in the forecast; if rain is likely all day, "
                    "the **least rainy** hours plus a slightly earlier departure often beat rushing at the end of the day."
                ),
                icon="🚌",
            )
        )
    elif trips_found == 0 and route:
        cards.append(
            TravelAdviceCard(
                kind="pick_trip",
                title="No buses matched — timing still matters",
                body=(
                    f"No trips matched **{route}** for that calendar day. Try **±1 day** in the forecast and search again; "
                    "often a nearby date shifts rain bands enough for a safer, more comfortable journey."
                ),
                icon="🚌",
            )
        )
    elif route:
        cards.append(
            TravelAdviceCard(
                kind="pick_trip",
                title="Next step for timing",
                body=(
                    f"Search **{route}** on your date in the trip finder (or ask me in one sentence with **from / to / date**). "
                    "Once you see departures, compare times against the hourly forecast for that day."
                ),
                icon="🚌",
            )
        )
    else:
        cards.append(
            TravelAdviceCard(
                kind="pick_trip",
                title="Narrow down route and date",
                body=(
                    "Tell me **where you are leaving from, where you are going, and the date** "
                    "(e.g. “Faridpur to Madhukhali tomorrow”) and I can list **live buses** to pair with the forecast."
                ),
                icon="🚌",
            )
        )

    return cards


def format_advice_cards_markdown(cards: list[TravelAdviceCard]) -> str:
    lines: list[str] = ["### Travel timing & weather tips", ""]
    for c in cards:
        icon = f"{c.icon} " if c.icon else ""
        lines.append(f"**{icon}{c.title}**\n{c.body}\n")
    return "\n".join(lines).strip() + "\n\n"
