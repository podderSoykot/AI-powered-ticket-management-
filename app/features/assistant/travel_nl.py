"""
Extract origin, destination, and travel date from free-text bus queries.

Examples:
- "I wanted to go faridpur to madhukhali provide me the available buses list"
- "from Dhaka to Magura on 2026-04-11, any buses?"
- "buses Jessore to Dhaka tomorrow"
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.features.transport.service import parse_travel_date

_BUS_WORDS = re.compile(
    r"\b(buses?|bus\s+list|trips?|schedules?|tickets?|available|booking|"
    r"going|travel|route|schedule|departure|seat\s+map)\b",
    re.I,
)

# "from Faridpur to Madhukhali" (multiword origin allowed; destination trimmed at word boundary)
_RE_FROM_TO = re.compile(
    r"\bfrom\s+([a-z][a-z0-9\-\s]{1,42}?)\s+to\s+([a-z][a-z0-9\-]{2,40})\b",
    re.I,
)

# "go faridpur to madhukhali" — single-token stops after ``to`` (word boundary)
_RE_GO_TO = re.compile(
    r"\b(?:go|heading|visit|travel)\s+([a-z][a-z0-9\-]{2,40})\s+to\s+([a-z][a-z0-9\-]{2,40})\b",
    re.I,
)

# "Jessore to Dhaka" when bus context exists (avoid "want to" etc.)
_RE_PLAIN_TO = re.compile(
    r"\b([a-z][a-z0-9\-]{3,35})\s+to\s+([a-z][a-z0-9\-]{3,35})\b",
    re.I,
)

def _no_trips_spelling_hint(frm: str, to: str) -> str:
    """Short NLP hint when zero trips — common BD city spelling variants."""
    parts: list[str] = []
    for label in (frm, to):
        low = label.strip().lower()
        if re.search(r"chit+a+g?ong|chatt+o?g?ram|chitt+agang", low):
            parts.append(
                "**Chittagong / Chattogram:** spellings like *Chitagong* are treated the same as *Chittagong* "
                "or *Chattogram* for matching."
            )
            break
        if re.search(r"jess?o+r|jash?o+r|josh?o+r", low):
            parts.append(
                "**Jessore:** spellings like *Jashore* or *Joshore* are treated like *Jessore* for matching."
            )
            break
    if not parts:
        parts.append(
            "**Spelling:** the assistant maps common typos (e.g. Chittagong ↔ Chattogram). "
            "If you still see nothing, the route may use a different stop name in our data — try the city shown on the operator schedule."
        )
    return parts[0]


_FALSE_ORIGINS = frozenset(
    {
        "want",
        "wanted",
        "able",
        "going",
        "get",
        "take",
        "the",
        "here",
        "there",
        "back",
        "time",
        "date",
        "see",
        "show",
        "give",
        "list",
        "need",
        "please",
        "me",
        "us",
    }
)


@dataclass(frozen=True)
class ParsedNaturalBusQuery:
    frm: str
    to: str
    on_date: date
    date_explicit: bool


def _clean_place(raw: str) -> str:
    s = " ".join(raw.split())
    return s.strip().title()


def _extract_date(text: str) -> date | None:
    t = text.strip()
    low = t.lower()
    if "tomorrow" in low:
        return date.today() + timedelta(days=1)
    if "today" in low:
        return date.today()
    m = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", t)
    if m:
        try:
            return date.fromisoformat(m.group(1))
        except ValueError:
            pass
    m2 = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2}|\d{4})\b", t)
    if m2:
        try:
            return parse_travel_date(f"{m2.group(1)}/{m2.group(2)}/{m2.group(3)}")
        except ValueError:
            pass
    return None


def _match_route(text: str) -> tuple[str, str] | None:
    for pat in (_RE_FROM_TO, _RE_GO_TO):
        m = pat.search(text)
        if m:
            a, b = _clean_place(m.group(1)), _clean_place(m.group(2))
            if len(a) >= 2 and len(b) >= 2:
                return a, b
    if not _BUS_WORDS.search(text):
        return None
    for m in _RE_PLAIN_TO.finditer(text):
        a_raw, b_raw = m.group(1).lower(), m.group(2).lower()
        if a_raw in _FALSE_ORIGINS or b_raw in _FALSE_ORIGINS:
            continue
        return _clean_place(m.group(1)), _clean_place(m.group(2))
    return None


def parse_natural_bus_query(text: str) -> ParsedNaturalBusQuery | None:
    """
    If the text looks like a bus search (route + optional date), return structured fields.
    Otherwise return None.
    """
    raw = (text or "").strip()
    if len(raw) < 8:
        return None
    pair = _match_route(raw)
    if not pair:
        return None
    frm, to = pair
    if _norm_eq(frm, to):
        return None
    on = _extract_date(raw)
    explicit = on is not None
    if on is None:
        on = date.today()
    return ParsedNaturalBusQuery(frm=frm, to=to, on_date=on, date_explicit=explicit)


def should_run_live_bus_search(text: str) -> bool:
    """Require bus/travel wording or explicit ``from X to`` so we do not query on random support text."""
    if _RE_FROM_TO.search(text) or _RE_GO_TO.search(text):
        return True
    if _BUS_WORDS.search(text):
        return True
    return False


def _norm_eq(a: str, b: str) -> bool:
    return a.strip().lower() == b.strip().lower()


def format_nl_bus_reply(parsed: ParsedNaturalBusQuery, trips: list) -> str:
    """Human-readable lead-in for chat (``trips`` are ``TripListItem`` instances)."""
    date_note = (
        ""
        if parsed.date_explicit
        else " *(no date in your message — used **today** for the search)*"
    )
    if not trips:
        hint = _no_trips_spelling_hint(parsed.frm, parsed.to)
        return (
            f"I searched **{parsed.frm} → {parsed.to}** on **{parsed.on_date.isoformat()}**{date_note} "
            "and found **no matching trips** on that calendar day (stops must appear **in order** on the same route). "
            "Try another date, a nearby stop, or check spelling.\n\n"
            + (f"{hint}\n\n" if hint else "")
        )
    lines: list[str] = [
        f"Here are **{len(trips)}** trip(s) for **{parsed.frm} → {parsed.to}** on "
        f"**{parsed.on_date.isoformat()}**{date_note}:",
    ]
    for t in trips[:15]:
        dep = t.departs_at.strftime("%Y-%m-%d %H:%M")
        lines.append(
            f"- **{t.bus_name}** — bus **{t.bus_number}** — departs **{dep}** — "
            f"**{t.available_seats}** seats free — fare **{t.ticket_price}**"
        )
    return "\n".join(lines) + "\n\n"
