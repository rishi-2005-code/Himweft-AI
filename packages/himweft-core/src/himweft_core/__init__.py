"""Small, dependency-free research tools derived from Himweft's capacity model."""
from math import fsum, isfinite
from collections.abc import Mapping, Sequence

__all__ = ["assess_commitments", "simulate_capacity"]


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite nonnegative number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is too large") from exc
    if not isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a finite nonnegative number")
    return number


def _total(values):
    try:
        return fsum(values)
    except OverflowError as exc:
        raise ValueError("total exceeds floating-point range") from exc


def assess_commitments(capacities: Mapping[str, float],
                       commitments: Sequence[tuple[str, str, float]]) -> dict:
    """Assess fixed consumer-provider requests; no implicit redistribution.

    Each commitment is (consumer, provider, requested slots).
    Independence is a concentration proxy, not a failure probability.
    """
    if not isinstance(capacities, Mapping):
        raise ValueError("capacities must be a mapping")
    if any(not isinstance(k, str) or not k.strip() for k in capacities):
        raise ValueError("provider IDs must be nonempty strings")
    cap = {k: _number(v, "capacity") for k, v in capacities.items()}
    requests = {k: [] for k in cap}
    arrangements = set()
    for consumer, provider, amount in commitments:
        if not isinstance(consumer, str) or not consumer.strip():
            raise ValueError("consumer IDs must be nonempty strings")
        if not isinstance(provider, str) or provider not in cap:
            raise ValueError(f"unknown provider: {provider}")
        amount = _number(amount, "request")
        if amount:
            arrangements.add((consumer, provider))
            requests[provider].append(amount)
    committed = {k: _total(v) for k, v in requests.items()}
    demand = _total(committed.values())
    providers = {k: {"requested": v, "capacity": cap[k],
                     "covered": min(v, cap[k]), "shortfall": max(0.0, v-cap[k])}
                 for k, v in committed.items()}
    covered = _total(p["covered"] for p in providers.values())
    shares = {k: v/demand for k, v in committed.items() if v} if demand else {}
    hhi = _total(x*x for x in shares.values())
    effective = 1/hhi if hhi else 0.0
    return {"demand": demand, "covered": covered,
            "shortfall": _total(p["shortfall"] for p in providers.values()),
            "coverage_percent": 100*(covered/demand) if demand else 0.0,
            "providers": providers, "provider_shares": shares,
            "concentration_index": hhi, "effective_providers": effective,
            "independence_score": min(100.0, 100*(effective/len(arrangements))) if arrangements else 0.0}


def simulate_capacity(daily_demand: float, daily_capacity: float,
                      demand_multipliers: Sequence[float],
                      availability: Sequence[float], *,
                      operating_start: int = 8, operating_hours: int = 8) -> dict:
    """Hourly fixed-capacity simulation; no queue, patient or causal model."""
    demand = _number(daily_demand, "daily demand")
    capacity = _number(daily_capacity, "daily capacity")
    if (type(operating_start) is not int or type(operating_hours) is not int
            or not 0 <= operating_start < 24
            or not 1 <= operating_hours <= 24-operating_start):
        raise ValueError("invalid operating window")
    if len(demand_multipliers) != len(availability) or not len(availability):
        raise ValueError("provide equally sized nonempty daily sequences")
    rows = []
    for day, (multiplier, available) in enumerate(zip(demand_multipliers, availability)):
        multiplier = _number(multiplier, "demand multiplier")
        available = _number(available, "availability")
        if available > 1:
            raise ValueError("availability must be between 0 and 1")
        day_demand = _number(demand*multiplier, "scaled demand")
        day_capacity = capacity*available
        for hour in range(24):
            active = operating_start <= hour < operating_start+operating_hours
            requested = day_demand/operating_hours if active else 0.0
            served = min(requested, day_capacity/operating_hours) if active else 0.0
            rows.append({"hour": 24*day+hour, "demand": requested,
                         "covered": served, "shortfall": requested-served})
    total = _total(row["demand"] for row in rows)
    covered = _total(row["covered"] for row in rows)
    return {"timeline": rows, "total_demand": total, "covered": covered,
            "shortfall": _total(row["shortfall"] for row in rows),
            "coverage_percent": 100*(covered/total) if total else 0.0}
