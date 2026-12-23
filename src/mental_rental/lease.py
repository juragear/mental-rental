"""Optional lease experiments. The unmodified lease uses three strikes."""

from dataclasses import replace
from .model import Rules, State, integer

TRIALS = ("two", "one", "inspection", "arrears", "renewal")


def trial(r: Rules, name: str) -> Rules:
    if carries(r) or name not in TRIALS or "jobs" not in r.scenario:
        raise ValueError("Unknown lease experiment")
    if name in ("two", "one"):
        return replace(
            r, config=dict(r.config, eviction_strikes=2 if name == "two" else 1)
        )
    return replace(r, scenario=dict(r.scenario, lease_trial=name + "-v1"))


def miss_cost(r: Rules, month: int, shortfall: int) -> int:
    if shortfall <= 0:
        return 0
    if carries(r):
        return 0
    mode = r.scenario.get("lease_trial")
    if mode == "renewal-v1" and month > r.config["lease_months"] - 3:
        return r.config["eviction_strikes"]
    if mode == "inspection-v1" and month % 3 == 0:
        return r.config["eviction_strikes"]
    if mode == "arrears-v1":
        share = r.scenario["household"]["rent"] // r.config["player_count"]
        return 2 if shortfall >= share else 1
    if mode not in (None, "inspection-v1", "renewal-v1"):
        raise ValueError("Unknown lease trial")
    return 1


def at_risk(r: Rules, month: int, strikes: int, gap: int = 1) -> bool:
    if carries(r):
        return bool(gap > 0 and month == r.config["lease_months"])
    return strikes + miss_cost(r, month, gap) >= r.config["eviction_strikes"]


OUTSTANDING = "outstanding-v1"


def outstanding(r: Rules) -> Rules:
    """Roll shortfalls into the shared bill, preserving the ordinary base split."""
    if (
        r.scenario.get("table", {}).get("edition") not in (3, 4)
        or not r.scenario.get("household", {}).get("default_split")
        or "secret" not in r.scenario
        or "lease_trial" in r.scenario
        or r.config["eviction_strikes"] != 3
    ):
        raise ValueError("Choose an unmodified v3 or v4 lease")
    return replace(r, scenario=dict(r.scenario, lease_trial=OUTSTANDING))


def carries(r: Rules) -> bool:
    return r.scenario.get("lease_trial") == OUTSTANDING


def balance(s: State) -> int:
    return integer(s.memory.get("outstanding", 0))


def invoice(r: Rules, s: State) -> int:
    return integer(r.scenario["household"]["rent"], 1) + balance(s)


def ballot_limit(r: Rules, gap: int) -> int:
    limit = integer(r.scenario["secret"]["cap"], 1)
    if carries(r) and r.scenario["table"].get("open_rescue"):
        return max(limit, gap)
    return limit


def record_payment(r: Rules, s: State, shortfall: int) -> None:
    """Apply to an isolated settlement or forecast only, including repeat misses."""
    if carries(r):
        s.memory = dict(s.memory, outstanding=integer(shortfall))
    else:
        s.strikes = min(
            r.config["eviction_strikes"], s.strikes + miss_cost(r, s.month, shortfall)
        )


def paid(before: State, after: State) -> bool:
    return before.strikes == after.strikes and not balance(after)


def lost(r: Rules, s: State) -> bool:
    if carries(r):
        return s.month == r.config["lease_months"] and balance(s) > 0
    return bool(s.strikes >= r.config["eviction_strikes"])


def danger(r: Rules, s: State) -> bool:
    if carries(r):
        return bool(s.month == r.config["lease_months"])
    return bool(s.strikes + 1 >= r.config["eviction_strikes"])
