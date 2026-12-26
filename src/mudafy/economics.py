"""Explicit assumptions, not inferred monetary savings."""
import math

def blocked_time(runs_per_day: float, minutes: float, people: float,
                 working_days: float, hourly_rate: float, currency: str):
    values = (runs_per_day, minutes, people, working_days, hourly_rate)
    if any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError("Assumptions must be finite and non-negative")
    if not currency.strip():
        raise ValueError("Currency is required")
    hours = runs_per_day * minutes * people * working_days / 60
    cost = hours * hourly_rate
    if not math.isfinite(hours) or not math.isfinite(cost):
        raise ValueError("Assumptions exceed numeric range")
    return {"person_hours": hours, "estimated_capacity_cost": cost,
            "currency": currency, "assumptions": dict(zip(
                ("runs_per_day", "minutes", "people", "working_days", "hourly_rate"), values)),
            "qualification": "Theoretical capacity cost, assumes fully blocked people and no overlapping waits. Not cash savings."}
