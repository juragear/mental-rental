"""Optional competition between bots over visible, repeatable scoring routes."""

from .bedroom_cards import get_card, reward
from .bedroom_play import Choice
from .bedrooms import COMMON, Home, SEATS
from .company_policy import visit
from .model import Data


def exposed(s: Home) -> dict[str, tuple[str, str]]:
    """A leading opponent relies on this symbol for a particular scoring card."""
    result: dict[str, tuple[str, str]] = {}
    for p in SEATS:
        if p == s.active or not s.points[p] or s.points[p] != max(s.points.values()):
            continue
        if (
            s.month == 12
            and s.turn >= 4
            and p not in {SEATS[(t + s.month - 1) % 4] for t in range(s.turn + 1, 8)}
        ):
            continue
        bed = [get_card(k, s.edition) for k in s.rooms[p]]
        supplies = {f.supplies for f in bed}
        for effect in bed:
            if not effect.vp:
                continue
            if effect.needs in supplies and reward(effect, False, s.edition)[0]:
                continue
            result.setdefault(effect.needs, (p, effect.name))
    return result


def severed(s: Home, c: Choice) -> list[str]:
    """Only the last copy of a *symbol* matters, even across different rooms."""
    if c.move.get("install", c.move["room"]) not in COMMON:
        return []
    removed = c.move["returns"]
    visible = {
        get_card(k, s.edition).supplies
        for room in COMMON
        for k in s.rooms[room]
        if k not in removed
    }
    visible.add(get_card(c.move["card"], s.edition).supplies)
    return [
        icon
        for k in removed
        if (icon := get_card(k, s.edition).supplies) not in visible
    ]


def disrupt(
    s: Home, options: list[Choice], default: Choice, pledged: int
) -> tuple[Choice, Data]:
    """Consider a scoring replacement worth up to half a VP in foregone utility."""
    targets = exposed(s)
    if default.move["room"] in COMMON and default.move["returns"]:
        for symbol in severed(s, default):
            targets.pop(symbol, None)
    chosen = default
    info: Data = {}
    for c in options:
        m = c.move
        if m["room"] not in COMMON or not m["returns"] or c.vp < max(1, default.vp):
            continue
        if (
            c == default
            or c.score + 50 <= default.score
            or (info and c.score <= chosen.score)
        ):
            continue
        v = visit(c)
        if s.cash[s.active] - m["cost"] + v["cash"] < (m["rent"] + 3) // 4 + pledged:
            continue
        for icon in severed(s, c):
            if icon not in targets:
                continue
            p, name = targets[icon]
            if v.get("partner", {}).get("player") == p and v["partner"]["vp"]:
                continue
            chosen = c
            info = dict(
                month=s.month,
                turn=s.turn,
                player=s.active,
                target=p,
                needs=icon,
                effect=name,
                removed=m["returns"],
                card=m["card"],
                foregone=default.score - c.score,
                alternative=default.move["index"],
            )
            break
    return chosen, info
