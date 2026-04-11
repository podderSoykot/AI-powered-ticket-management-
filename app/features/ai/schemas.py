from typing import Literal, Self

from pydantic import BaseModel, Field

PriorityLevel = Literal["low", "medium", "high", "critical"]
SentimentLabel = Literal["frustrated", "neutral", "satisfied"]
DepartmentQueue = Literal[
    "operations",
    "maintenance",
    "finance",
    "customer_experience",
    "general",
]


class ExtractedEntities(BaseModel):
    bus_name: str | None = None
    route_label: str | None = None
    travel_date: str | None = Field(
        default=None, description="ISO date YYYY-MM-DD when identifiable"
    )


class AILabel(BaseModel):
    category: str = Field(min_length=1, max_length=80)
    subcategory: str | None = Field(default=None, max_length=80)


class TicketAIClassification(BaseModel):
    """Structured output from the classifier (LLM or local rules)."""

    primary_category: str = Field(min_length=1, max_length=100)
    labels: list[AILabel] = Field(default_factory=list)
    priority: PriorityLevel = "medium"
    sentiment: SentimentLabel = "neutral"
    department: DepartmentQueue = "general"
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    extracted: ExtractedEntities = Field(default_factory=ExtractedEntities)
    model_used: str = Field(default="keyword:mock-v2", max_length=120)

    def labels_as_strings(self) -> list[str]:
        out: list[str] = []
        for lb in self.labels:
            if lb.subcategory:
                out.append(f"{lb.category}/{lb.subcategory}")
            else:
                out.append(lb.category)
        if self.primary_category and not out:
            out.append(self.primary_category)
        return list(dict.fromkeys(out))

    @classmethod
    def from_llm_dict(cls, data: dict) -> Self:
        """Best-effort parse of ``response_format: json_object`` payloads."""
        ext = data.get("extracted") or data.get("entities") or {}
        if not isinstance(ext, dict):
            ext = {}
        extracted = ExtractedEntities(
            bus_name=ext.get("bus_name") or ext.get("bus"),
            route_label=ext.get("route_label") or ext.get("route"),
            travel_date=ext.get("travel_date") or ext.get("date"),
        )
        raw_labels = data.get("labels") or data.get("issues") or []
        labels: list[AILabel] = []
        if isinstance(raw_labels, list):
            for item in raw_labels:
                if isinstance(item, str):
                    s = item.strip()
                    if "/" in s:
                        a, b = s.split("/", 1)
                        labels.append(AILabel(category=a.strip()[:80], subcategory=b.strip()[:80] or None))
                    elif s:
                        labels.append(AILabel(category=s[:80], subcategory=None))
                elif isinstance(item, dict):
                    cat = str(item.get("category") or item.get("type") or "").strip()
                    sub = item.get("subcategory") or item.get("sub_type")
                    if cat:
                        labels.append(
                            AILabel(
                                category=cat[:80],
                                subcategory=str(sub).strip()[:80] if sub else None,
                            )
                        )
        pri = str(data.get("primary_category") or data.get("category") or "general").strip() or "general"
        pr = str(data.get("priority") or "medium").lower()
        if pr not in ("low", "medium", "high", "critical"):
            pr = "medium"
        sent = str(data.get("sentiment") or "neutral").lower()
        if sent not in ("frustrated", "neutral", "satisfied"):
            sent = "neutral"
        raw_dept = str(data.get("department") or data.get("routing_department") or "general").lower().strip()
        raw_dept = raw_dept.replace(" ", "_")
        allowed = frozenset({"operations", "maintenance", "finance", "customer_experience", "general"})
        aliases: dict[str, DepartmentQueue] = {
            "ops": "operations",
            "billing": "finance",
            "payment": "finance",
            "cx": "customer_experience",
            "support": "customer_experience",
            "customer_support": "customer_experience",
        }
        if raw_dept in allowed:
            dept = raw_dept  # type: ignore[assignment]
        else:
            dept = aliases.get(raw_dept, "general")
        conf = data.get("confidence")
        try:
            c = float(conf) if conf is not None else 0.8
        except (TypeError, ValueError):
            c = 0.8
        c = max(0.0, min(1.0, c))
        return cls(
            primary_category=pri[:100],
            labels=labels,
            priority=pr,  # type: ignore[arg-type]
            sentiment=sent,  # type: ignore[arg-type]
            department=dept,
            confidence=c,
            extracted=extracted,
            model_used=str(data.get("model_used") or "openai")[:120],
        )
