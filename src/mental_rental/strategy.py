"""Rule-independent preferences. Inputs are estimates expressed in common utility units."""

from math import isfinite

AXES = (
    "progress",
    "cash",
    "options",
    "position",
    "competition",
    "trust",
    "safety",
    "trade",
)


def preferences(changes: dict[str, float]) -> dict[str, float]:
    if not isinstance(changes, dict) or set(changes).difference(AXES):
        raise ValueError("Unknown strategy dimension")
    for x in changes.values():
        if type(x) not in (int, float) or not isfinite(x) or x < 0:
            raise ValueError("Expected a finite nonnegative preference")
    return {name: float(changes.get(name, 1.0)) for name in AXES}


def utility(weights: dict[str, float], **signals: float) -> float:
    """The same trade-off applies to immediate choices and projected outcomes."""
    return sum(weights[name] * amount for name, amount in signals.items())
