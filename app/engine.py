"""Deterministic, explainable product recommender with built-in guardrails."""
from __future__ import annotations

import re
import time
import uuid
from collections import Counter, deque
from typing import Any

PROTECTED_FIELDS = frozenset(
    {"gender", "age", "ethnicity", "race", "religion", "disability", "demographic"}
)
REQUIRED_ITEM_FIELDS = ("id", "name", "category", "price")

PREFERENCE_WEIGHT = 30  # the shopper told us this directly
BEHAVIOUR_WEIGHT = 10  # inferred from browsing
RECENT_CATEGORY_BONUS = 3  # tie-breaker towards the current session


def normalise(value: Any) -> str:
    """Lower-case and treat punctuation as spaces, so 'Carry-On' equals 'carry on'."""
    return " ".join(re.findall(r"\w+", str(value or "").lower().replace("_", " ")))


def _contains_phrase(text: str, phrase: str) -> bool:
    """Whole-word match: 'art' must not match 'smart'."""
    return f" {phrase} " in f" {text} "


def _categories(events: list[dict]) -> list[str]:
    return [c for c in (normalise(e.get("category")) for e in events) if c]


class Monitor:
    """In-memory metrics over the most recent requests."""

    def __init__(self, window: int = 100) -> None:
        self.events: deque[dict[str, Any]] = deque(maxlen=window)

    def record(self, **event: Any) -> None:
        self.events.append({"at": round(time.time(), 3), **event})

    def snapshot(self) -> dict[str, Any]:
        events = list(self.events)
        latency = sum(e["latency_ms"] for e in events) / max(len(events), 1)
        return {
            "requests": len(events),
            "avg_latency_ms": round(latency, 3),
            "grounding_failures": sum(not e["grounded"] for e in events),
            "intent_shifts": sum(e["intent_shift"] for e in events),
        }


class RecommendationAgent:
    """Ranks catalog items, explains each choice and asks when intent looks different."""

    def __init__(self, monitor: Monitor | None = None) -> None:
        self.monitor = monitor or Monitor()

    def recommend(
        self, profile: dict, session_events: list[dict], catalog: list[dict], limit: int = 3
    ) -> dict:
        started = time.perf_counter()
        validate_request(profile, session_events, catalog)

        recommendations = self._rank(profile, session_events, catalog, limit)
        in_stock = {item["id"] for item in catalog if item.get("in_stock")}
        grounded = all(r["id"] in in_stock for r in recommendations)
        history = profile.get("behaviour", [])
        shifted_to = self._intent_shift(history, session_events)
        invariant = self._counterfactual_check(
            profile, session_events, catalog, limit, recommendations
        )

        trace_id = uuid.uuid4().hex[:12]
        self.monitor.record(
            trace_id=trace_id,
            latency_ms=(time.perf_counter() - started) * 1000,
            grounded=grounded,
            intent_shift=shifted_to is not None,
        )
        return {
            "trace_id": trace_id,
            "recommendations": recommendations,
            "active_learning": self._clarifying_question(history, shifted_to, catalog),
            "explanation": self._explain(recommendations),
            "guardrails": {
                "catalog_grounded": grounded,
                "protected_attributes_changed_ranking": not invariant,
                "human_review_required": not (grounded and invariant),
            },
            "monitor": self.monitor.snapshot(),
        }

    @staticmethod
    def _rank(profile: dict, session: list[dict], catalog: list[dict], limit: int) -> list[dict]:
        profile = {k: v for k, v in profile.items() if k not in PROTECTED_FIELDS}
        recent = set(_categories(session))
        weights = dict.fromkeys(_categories(profile.get("behaviour", [])), BEHAVIOUR_WEIGHT)
        weights.update(dict.fromkeys(recent, BEHAVIOUR_WEIGHT))
        for preference in profile.get("preferences", []):
            if normalise(preference):
                weights[normalise(preference)] = PREFERENCE_WEIGHT

        ranked = []
        for item in catalog:
            if not item.get("in_stock"):
                continue
            category = normalise(item["category"])
            labels = [normalise(item["name"]), category, *map(normalise, item.get("tags", []))]
            evidence = sorted(s for s in weights if any(_contains_phrase(l, s) for l in labels))
            score = sum(weights[s] for s in evidence)
            score += RECENT_CATEGORY_BONUS if category in recent else 0
            ranked.append(
                {
                    **{field: item[field] for field in REQUIRED_ITEM_FIELDS},
                    "score": score,
                    "evidence": evidence or ["no direct match"],
                }
            )
        return sorted(ranked, key=lambda r: (-r["score"], str(r["id"])))[:limit]

    def _counterfactual_check(
        self, profile: dict, session: list[dict], catalog: list[dict], limit: int, baseline: list[dict]
    ) -> bool:
        """Re-rank with each protected attribute changed; the result must not move."""
        return all(
            self._rank({**profile, field: "counterfactual"}, session, catalog, limit) == baseline
            for field in PROTECTED_FIELDS
        )

    @staticmethod
    def _intent_shift(history: list[dict], session: list[dict]) -> str | None:
        """Return the new category when the session has nothing in common with history."""
        old, new = _categories(history[-10:]), _categories(session[-5:])
        if not old or not new or set(old) & set(new):
            return None
        return Counter(new).most_common(1)[0][0]

    @staticmethod
    def _clarifying_question(
        history: list[dict], shifted_to: str | None, catalog: list[dict]
    ) -> dict | None:
        if shifted_to is None:
            return None
        usual = Counter(_categories(history)).most_common(1)[0][0]
        return {
            "question": f"You usually browse {usual}, but recently looked at {shifted_to}. "
            "Is this a new shopping goal?",
            "options": sorted({i["category"] for i in catalog if i.get("in_stock")})[:4],
        }

    @staticmethod
    def _explain(recommendations: list[dict]) -> str:
        if not recommendations:
            return "No in-stock catalog items are available."
        reasons = "; ".join(f"{r['name']} ({', '.join(r['evidence'])})" for r in recommendations)
        return f"Based only on stated preferences and browsing activity: {reasons}."


def validate_request(profile: Any, session_events: Any, catalog: Any) -> None:
    """Raise ValueError with a useful message for malformed input."""
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")
    if not isinstance(profile.get("preferences", []), list):
        raise ValueError("profile.preferences must be a list")
    for name, rows in (
        ("profile.behaviour", profile.get("behaviour", [])),
        ("session_events", session_events),
        ("catalog", catalog),
    ):
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError(f"{name} must be a list of objects")
    for position, item in enumerate(catalog):
        missing = [field for field in REQUIRED_ITEM_FIELDS if field not in item]
        if missing:
            raise ValueError(f"catalog[{position}] is missing: {', '.join(missing)}")
        if not isinstance(item.get("tags", []), list):
            raise ValueError(f"catalog[{position}].tags must be a list")


def fairness_audit(rows: list[dict], max_parity_gap: float = 0.15) -> dict:
    """Offline screening: compare recommendation rates among eligible people per group."""
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("rows must be a list of objects")
    outcomes: dict[str, list[bool]] = {}
    for row in rows:
        if row.get("eligible", True):
            outcomes.setdefault(str(row.get("group", "unknown")), []).append(
                bool(row.get("recommended"))
            )
    rates = {group: sum(results) / len(results) for group, results in outcomes.items()}
    comparable = len(rates) >= 2
    gap = max(rates.values()) - min(rates.values()) if comparable else None
    return {
        "rates": rates,
        "parity_gap": round(gap, 4) if comparable else None,
        "threshold": max_parity_gap,
        "passed": gap <= max_parity_gap if comparable else None,
        "note": "Screening metric only, not proof of fairness."
        if comparable
        else "Need eligible rows from at least two groups to compare.",
    }
