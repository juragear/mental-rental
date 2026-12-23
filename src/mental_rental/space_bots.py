"""Room bargaining from visible cash, turns, scores and earlier displacements."""

from dataclasses import replace

from .engine import Action, control, price, score
from .model import Rules, State
from .lease import danger
from .social import adaptive, trust

Reply = tuple[Action, int, list[str]]


def returning(s: State, p: str, a: Action, item: str) -> bool:
    """Has the same piece just lost this space to the one it would replace?"""
    record = s.memory.get("returns", {}).get(a.room)
    if not record:
        return False
    month, victim, actor, old, new = record
    return bool(
        month >= s.month - 1
        and (victim, actor) == (p, s.installed[item][0])
        and (old, new) == (a.card, item)
    )


def reply_cost(r: Rules, s: State, p: str, a: Action, item: str) -> int | None:
    """Could the owner legally challenge the incoming piece straight back?"""
    if r.cards[item].slots != r.cards[a.card].slots:
        return None
    # The challenge started with a full room. A second removal from this
    # room or losing control makes a forced reversal unavailable.
    if any(k != item and s.installed[k][1] == a.room for k in a.returns):
        return None
    installed = {k: who for k, who in s.installed.items() if k not in a.returns}
    installed[a.card] = p, a.room
    if control(r, replace(s, installed=installed), a.room) != p:
        return None
    return price(r, s, replace(a, card=item))


def recapture_risk(r: Rules, s: State, p: str, a: Action) -> float:
    """Discount exposed VP in the plan, without promising a rival will attack."""
    if a.mode != "challenge" or not adaptive(r, p):
        return 0.0
    item = next(k for k in a.returns if s.installed[k][0] != p)
    q = s.installed[item][0]
    wallet = s.players[q]
    cost = reply_cost(r, s, p, a, item)
    if cost is None:
        return 0.0
    if not s.actions[q]:
        if s.month == r.config["lease_months"]:
            return 0.0
        # They need to survive the bill, and today's discount will expire.
        cost = r.cards[item].price + r.config["challenge_surcharge"]
        available = max(0, wallet.cash - wallet.rent)
        exposure = 0.18
    else:
        available = wallet.cash
        exposure = 0.45
    if available < cost:
        return 0.0
    if returning(s, p, a, item):
        exposure += 0.25
    if s.actions[q] == 1 and available - cost < wallet.rent:
        exposure *= 0.5
    return exposure * r.cards[a.card].vp


def withhold(r: Rules, s: State, p: str, a: Action, item: str, leader: int) -> bool:
    """Avoid subsidising an immediate reversal or a rival's winning tiebreak."""
    q = s.installed[item][0]
    rival = s.players[q]
    late = s.month == r.config["lease_months"]
    if not adaptive(r, p):
        return late and score(r, s, q) == leader
    me = s.players[p]
    if me.cash - price(r, s, a) < me.rent or (danger(r, s) and rival.cash < rival.rent):
        return False
    cost = reply_cost(r, s, p, a, item)
    if s.actions[q] and cost is not None:
        if rival.cash + 1 == cost or rival.cash + 1 == cost + rival.rent:
            return True
    if late and score(r, s, q) == leader:
        return True
    return returning(s, p, a, item) and trust(s, p, q) < 0 and rival.cash >= rival.rent


def refusal(r: Rules, s: State, p: str, a: Action, item: str, leader: int) -> str:
    q = s.installed[item][0]
    owner, guest = s.players[q], s.players[p]
    left = guest.cash - price(r, s, a)
    last_strike = danger(r, s)
    if owner.cash < owner.rent:
        return ""
    if adaptive(r, q):
        if last_strike and left < guest.rent:
            return ""
        cost = reply_cost(r, s, p, a, item)
        if cost is not None and s.actions[q] and owner.cash + 1 == cost + owner.rent:
            return ""
        swing = r.cards[a.card].vp - sum(
            r.cards[k].vp for k in a.returns if s.installed[k][0] == p
        )
        if score(r, s, p) + swing >= leader and left < guest.rent:
            return "If you want the lead, pay the full challenge fee."
        if returning(s, p, a, item) and left < guest.rent:
            return "We just swapped those. Pay the bank this time."
    elif score(r, s, p) == leader and left < guest.rent and not last_strike:
        if trust(s, q, p) >= 0:
            return "You'd be short on rent if you pushed me out."
    if trust(s, q, p) < 0:
        return "I don't trust you."
    return ""


def bargain_space(
    r: Rules, s: State, p: str, a: Action, agreed: Action, item: str
) -> Reply:
    q = s.installed[item][0]
    leader = max(score(r, s, seat) for seat in s.order)
    if withhold(r, s, p, a, item, leader):
        return a, 0, []
    lines = [f"{q}, $1 to take back your {r.cards[item].name}?"]
    reason = refusal(r, s, p, a, item, leader)
    if reason:
        lines.extend([f"{q} declined. {reason}", "I'll pay the bank to challenge."])
        return a, 0, lines
    lines.append(f"{q} agreed. I pay {q} $1 for the space.")
    return agreed, 1, lines
