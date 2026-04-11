import asyncio


async def classify_ticket(description: str) -> dict[str, str]:
    # Simulated non-blocking AI call; replace with provider API integration.
    await asyncio.sleep(0.05)
    lowered = description.lower()
    if "payment" in lowered or "bill" in lowered:
        return {"category": "billing", "priority": "high"}
    if "error" in lowered or "bug" in lowered or "crash" in lowered:
        return {"category": "technical", "priority": "high"}
    if "login" in lowered or "password" in lowered:
        return {"category": "account", "priority": "medium"}
    return {"category": "general", "priority": "medium"}
