"""Short-horizon policy for the Bedrooms capacity experiment. No trading."""

from dataclasses import dataclass, replace

from .bedroom_cards import get_card, reward
from .bedrooms import COMMON, TARGET, Home, moves
from .model import Data


@dataclass(frozen=True)
class Choice:
    move: Data
    visit: int | None
    score: int
    vp: int


def setup_value(
    bed: list[str], public: set[str], shared: bool, edition: str = "base"
) -> int:
    """Estimate the best repeatable payoff with some credit for an unfinished pair."""
    cards = [get_card(k, edition) for k in bed]
    local = {c.supplies for c in cards}
    best = 0
    for c in cards:
        private = (95 if shared else 135) if c.needs in local else 0
        common = (135 if shared else 95) if c.needs in public else 0
        payoff = 100 * c.vp + 12 * c.cash + 18 * c.draws
        pv, pc, pd = reward(c, False, edition)
        local_value = 100 * pv + 12 * pc + 18 * pd
        best = max(best, max(payoff * max(45, common), local_value * private) // 100)
    return best


def investment(s: Home, m: Data, shared: bool, prior: int, public: set[str]) -> int:
    if m["kind"] != "Play" or s.turn >= 4 and s.month == 12:
        return 0
    p, room = s.active, m.get("install", m["room"])
    bed = s.rooms[p]
    if room == p:
        bed = [k for k in bed if k not in m["returns"]] + [m["card"]]
    else:
        public = {
            get_card(k, s.edition).supplies
            for t in COMMON
            for k in s.rooms[t]
            if k not in m["returns"]
        } | {get_card(m["card"], s.edition).supplies}
    return setup_value(bed, public, shared, s.edition) - prior


def rival_gain(s: Home, v: Data) -> int:
    """Discount helping a rival, especially a gift that would put them over target."""
    partner = v.get("partner")
    if not partner:
        return 0
    other = s.points[partner["player"]]
    mine = s.points[s.active] + v["vp"]
    final = other + partner["vp"]
    if partner["vp"] and final >= TARGET and final >= mine:
        return 220
    weight = 3 if final >= mine else 1
    return weight * (13 * partner["vp"] + partner["cash"] + 2 * partner["draws"])


def rank(
    s: Home, m: Data, visit: int | None, base: int, shared: bool, commitment: int = 0
) -> Choice:
    p = s.active
    v = m["visits"][visit] if visit is not None else {}
    vp = v.get("vp", 0)
    money = s.cash[p] - m["cost"] + v.get("cash", 0) + 8 * (m["kind"] == "Work")
    reserve = max(0, (m["rent"] + 3) // 4 + commitment)
    dollars = 6 * min(money, reserve + 3) + min(money, 16)
    danger = s.turn >= 4 or s.month == 12 or s.points[p] + vp >= TARGET
    risk = (32 if danger else 5) * max(0, reserve - money)
    draws = int(m["kind"] == "Draw") + v.get("draws", 0)
    draw = 0 if s.month == 12 and s.turn >= 4 else 18
    preferred = bool(v) and (m["room"] in COMMON) == shared
    return Choice(
        m,
        visit,
        base
        + 100 * vp
        + dollars
        - risk
        + draws * draw
        + 3 * preferred
        - rival_gain(s, v),
        vp,
    )


def choices(
    s: Home, shared: bool = False, *, confined: bool = False, commitment: int = 0
) -> list[Choice]:
    """Use only the active hand, public position and draw count. Ties follow legal order."""
    if not (p := s.active):
        raise ValueError("Expected an active player")
    visible = replace(
        s, hands={p: s.hands[p]}, deck=["?"] * len(s.deck), reserve=[], seed=0
    )
    public = {get_card(k, s.edition).supplies for t in COMMON for k in s.rooms[t]}
    if confined:
        public = set()
    prior = setup_value(s.rooms[p], public, shared, s.edition)
    candidates = []
    home_values: dict[tuple[str, tuple[str, ...]], int] = {}
    for m in moves(visible):
        if confined and m["room"] in COMMON:
            continue
        if m.get("install") == p:
            base = home_values[m["card"], tuple(m["returns"])]
        else:
            base = investment(visible, m, shared, prior, public) - len(m["returns"])
            if m["room"] == p and m["kind"] == "Play":
                home_values[m["card"], tuple(m["returns"])] = base
        candidates.append(rank(visible, m, None, base, shared, commitment))
        for i in range(len(m["visits"])):
            candidates.append(rank(visible, m, i, base, shared, commitment))
    return candidates


def choose(s: Home, shared: bool = False) -> Choice:
    return max(choices(s, shared), key=lambda c: c.score)


def compare(s: Home, shared: bool = False) -> tuple[Choice, Choice]:
    """Hold the pre-move board fixed. Only the number of seats changes."""
    actual = choose(s, shared)
    if s.capacity == 4 or all(len(s.doors.get(t, [])) < s.capacity for t in COMMON):
        return actual, actual
    return actual, choose(replace(s, capacity=4), shared)
