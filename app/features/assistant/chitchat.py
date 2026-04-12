"""Fast-path replies for greetings and light prompts — skips OpenAI / heavy classification."""

from __future__ import annotations

import re

from app.features.assistant.schemas import AssistantAnalysis

_MAX_LEN = 180

# Do not treat likely route / date questions as small talk.
_ROUTEISH = re.compile(r"\bto\b.*\b(from|between)\b|\bfrom\b.*\bto\b", re.I)
_DATEISH = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b|\b\d{1,2}[/.-]\d{1,2}[/.-](20)?\d{2}\b", re.I)

_GREETING = re.compile(
    r"^("
    r"hi+\b|hello\b|hey\b|yo\b|hiya\b|howdy\b|"
    r"good\s*(morning|afternoon|evening|day)\b|"
    r"namaste\b|salam\b|assalam|salaam|"
    r"what'?s\s*up\b|sup\b|how\s*(are|r)\s*you\b|"
    r"you\s*there\b|anyone\s*(here|there)\b"
    r")[\s!.,?]*$",
    re.I,
)
_THANKS = re.compile(
    r"^(thanks?|thank\s+you|thx|ty|much\s+appreciated|appreciate\s*(it|that)|"
    r"that\s*helped|perfect|awesome|great\s*job)\b[\s!.,?]*$",
    re.I,
)
_BYE = re.compile(
    r"^(bye+|goodbye|see\s*you|later|gotta\s*go|have\s*a\s*good\s*(day|one))\b[\s!.,?]*$",
    re.I,
)
_HELP = re.compile(
    r"^(what\s*(can|do)\s*you\s*(do|help)|how\s*can\s*you\s*help|"
    r"what\s*are\s*you|who\s*are\s*you|capabilities|"
    r"help\s*me\b|i\s*need\s*help)\b",
    re.I,
)
_ACK = re.compile(r"^(ok(ay)?|k|sure|got\s*it|understood|alright|fine|yep|yes|nope|nah)\b[\s!.,?]*$", re.I)


def _analysis(kind: str, intents: list[str], actions: list[str]) -> AssistantAnalysis:
    return AssistantAnalysis(
        primary_category="conversation",
        labels=[kind],
        priority="low",
        sentiment="neutral",
        department="general",
        confidence=0.92,
        model_used="assistant:chitchat-v1",
        entities={"chitchat_kind": kind},
        intents_detected=intents,
        suggested_actions=actions,
    )


_DEFAULT_ACTIONS = [
    "**Buses** — name two stops and a day, e.g. *Dhaka to Jessore tomorrow*.",
    "**Weather / timing** — ask if it’s a good time to travel or what to watch for.",
    "**Support** — delays, seats, refunds; sign in on the full assistant page to file a ticket.",
]


def maybe_chitchat_response(
    last_user_message: str,
    *,
    has_structured_context: bool,
) -> tuple[str, AssistantAnalysis] | None:
    """
    Return (reply, analysis) for short social / meta prompts when there is no pasted ticket
    or linked ticket forcing the full NLP pipeline.
    """
    if has_structured_context:
        return None
    raw = (last_user_message or "").strip()
    if not raw or len(raw) > _MAX_LEN:
        return None
    low = raw.lower()
    if _DATEISH.search(low) or _ROUTEISH.search(low):
        return None

    if _GREETING.match(low):
        reply = (
            "**Hello!** Glad you’re here.\n\n"
            "I can help with **bus routes and times**, **weather / travel timing tips**, and **support-style** "
            "questions (delays, seats, payments). Just describe your trip or issue in your own words.\n\n"
            "Open the **full assistant** from the link in this panel if you want to **scan a ticket** or **file a complaint**."
        )
        return reply, _analysis(
            "greeting",
            ["smalltalk_greeting"],
            _DEFAULT_ACTIONS,
        )

    if _THANKS.match(low):
        reply = (
            "**You’re welcome!** If anything else comes up about your journey, ask anytime — "
            "routes, timing, or support."
        )
        return reply, _analysis(
            "thanks",
            ["smalltalk_thanks"],
            ["Book another trip search, or sign in to follow up on a support ticket if needed."],
        )

    if _BYE.match(low):
        reply = "**Take care** — safe travels. Tap Help again whenever you need us."
        return reply, _analysis("goodbye", ["smalltalk_goodbye"], _DEFAULT_ACTIONS)

    if _HELP.match(low):
        reply = (
            "I’m your **bus travel assistant**. Try things like:\n\n"
            "- **Schedules:** *Faridpur to Madhukhali next Friday*\n"
            "- **Weather / timing:** *Is tomorrow a bad day to travel by bus?*\n"
            "- **Problems:** *My bus was late and I missed my connection*\n\n"
            "I’ll route serious issues toward the right **support queue** in the background; for deep help "
            "(ticket scan, filing a ticket), use the **full assistant** page."
        )
        return reply, _analysis(
            "capabilities",
            ["smalltalk_help", "meta_capabilities"],
            _DEFAULT_ACTIONS,
        )

    if _ACK.match(low):
        reply = "Sounds good — **ask away** whenever you’re ready (route + date works best for buses)."
        return reply, _analysis("ack", ["smalltalk_ack"], _DEFAULT_ACTIONS)

    return None
