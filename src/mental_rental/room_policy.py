"""Public-board policies for the finished-room trial. No knowledge of rival hands."""

from collections import Counter
from dataclasses import dataclass, field
from .card_trial import thematic, utility, reward
from .ownership_trial import BIDS, TITLE, alternative, compensation, title_sale
from .finished_rooms import advance
from .engine import eligible, install, price
from .planner import visible, clone
from .territory import Action, slots
from .model import Rules, State, Data
from .finished_rooms import Design, Board, board, available, legal, value, stage, use


@dataclass
class Month:
    spent: Counter[str] = field(default_factory=Counter)
    used: set[str] = field(default_factory=set)


def benefits(
    r: Rules, s: State, d: Design, b: Board, p: str, used: set[str], draws: bool = False
) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    mine: list[tuple[int, str]] = []
    other: list[tuple[int, str]] = []
    for k, (q, t) in s.installed.items():
        if k in used or (q != p and r.rooms[t].beds):
            continue
        if thematic(r):
            if r.cards[k].category != "Amenity" or (
                draws and not reward(r, s, p, k, 0).draws
            ):
                continue
            amount = utility(r, s, p, k, d.uplift * int(t in b.full))
            if amount <= 0:
                continue
        else:
            amount = value(r, s, d, b, k)
        (mine if p == q else other).append((amount, k))
    return mine, other


def visit_choice(
    r: Rules,
    s: State,
    d: Design,
    p: str,
    m: Month,
    tactics: dict[str, str],
    draws: bool = False,
) -> Data:
    if available(d, s, p, m.spent) < 1:
        return {}
    b = board(r, s, d)
    mine, other = benefits(r, s, d, b, p, m.used, draws)
    own, k = max(mine, default=(0, ""))
    visit = dict(item=k, fee=0, payout=own)
    if tactics.get(p) == "solo":
        return visit
    for gross, i in sorted(other, reverse=True):
        side = 0
        if thematic(r):
            effect = reward(r, s, p, i, 0)
            side = effect.host_cash + 3 * effect.host_draws
        limit = min(s.players[p].cash, gross - own - 1)
        if limit < 0 or (limit == 0 and side == 0):
            break
        q = s.installed[i][0]
        demand = 1 + int(s.actions[q] > 0) + int(b.points[p] > b.points[q])
        demand = max(0, demand - side)
        policy = tactics.get(q)
        if policy == "free":
            demand = 0
        if policy == "premium":
            demand = gross - 1
        floor = (
            demand
            if policy == "premium"
            else int(demand > 0) + int(b.points[p] >= d.target - 1)
        )
        bid = min(limit, demand)
        visit["quote"] = [q, i, demand, bid]
        if policy not in ("deny", "solo") and (bid >= floor or bid == demand):
            visit.update(item=i, fee=bid, payout=gross)
        break
    return visit


def goal_value(r: Rules, s: State, p: str) -> float:
    possible = [
        r.cards[k].vp
        for k in s.players[p].hand
        if r.cards[k].goal and eligible(r, s, p, k)
    ]
    return max(possible, default=0) + 0.25 * (sum(possible) - max(possible, default=0))


def progress(r: Rules, s: State, d: Design, p: str, b: Board) -> float:
    potential = 0.0
    for room in sorted({t for owner, t in s.installed.values() if owner == p}):
        if room in b.full:
            continue
        size = r.rooms[room].slots
        fraction = sum(slots(r, s, room).values()) / size
        if fraction < 1:
            potential += fraction * (d.bedroom(size) if r.rooms[room].beds else d.share)
    return potential


def advantage(
    r: Rules, s: State, d: Design, p: str, w: dict[str, float], b: Board
) -> float:
    top = max(b.points[q] for q in s.order if q != p)
    remaining = min(1, (12 - s.month + (2 - s.round) / 2) / 2)
    potential = progress(r, s, d, p, b) * remaining
    control = sum(q == p for q in b.leaders.values())
    return (
        b.points[p] * w["progress"]
        - 0.55 * top * w["competition"]
        + 0.75 * goal_value(r, s, p) * w["options"]
        + 0.6 * potential
        + 0.32 * control * w["position"] * remaining
    )


def earnings(r: Rules, s: State, d: Design, p: str, m: Month, b: Board) -> int:
    if available(d, s, p, m.spent) < 1:
        return 0
    mine, other = benefits(r, s, d, b, p, m.used)
    return max(max(mine, default=(0, ""))[0], max(other, default=(0, ""))[0] - 2)


def quote_space(
    r: Rules, a: Action, before: Board, after: Board, s: State | None = None
) -> int | None:
    """Diagnostic owner policy. Quote only against a single consenting housemate."""
    if not a.approvals:
        return 0
    if (
        r.scenario.get("market_probe") not in BIDS
        or len(a.approvals) != 1
        or a.mode != "agreed"
        or r.rooms[a.room].beds
    ):
        return None
    owner = a.approvals[0]
    return compensation(r, s, a) + max(0, before.points[owner] - after.points[owner])


def can_ask(r: Rules, a: Action, moves: list[Action]) -> bool:
    """Keep the existing challenge negotiation when a forced move is possible."""
    if not a.approvals:
        return True
    if r.scenario.get("market_probe") not in BIDS or len(a.approvals) != 1:
        return False
    return (
        a.mode == "agreed"
        and not r.rooms[a.room].beds
        and not any(
            x.mode == "challenge"
            and (x.card, x.room, x.returns) == (a.card, a.room, a.returns)
            for x in moves
        )
    )


def choose(r: Rules, s: State, d: Design, p: str, m: Month, policy: str) -> Action:
    s = visible(s, p)
    w = r.scenario["planner"]["profiles"][p]["weights"].copy()
    if policy == "landlord":
        w["position"] = 5.0
    moves = legal(r, s, d, m.spent)
    b = board(r, s, d)
    now = advantage(r, s, d, p, w, b)
    reserve = (b.rent + 3) // 4 if policy != "freeride" else 0
    wallet = s.players[p].cash
    stock = sum(bool(r.cards[k].rooms) for k in s.players[p].hand)
    last = s.month == 12 and s.round == 2
    score = 0.12 + min(1, max(0, reserve + 3 - wallet) / 8) * w["cash"]
    if wallet < reserve and s.round == 2:
        score += w["safety"] * (0.6 + 0.55 * s.strikes)
    best = moves[0]
    for a in moves[1:]:
        if a.kind == "Draw":
            gain = (
                0.0
                if last
                else (0.48 + 0.34 * w["options"] + 0.20 * w["trade"])
                / (1 + 0.45 * stock)
            )
        elif not can_ask(r, a, moves) or (
            policy == "late" and s.round == 1 and a.mode == "challenge"
        ):
            continue
        else:
            t = clone(s)
            install(r, t, p, a)
            after = board(r, t, d)
            fee = quote_space(r, a, b, after, s)
            if fee is None or t.players[p].cash < fee:
                continue
            t.players[p].cash -= fee
            income = earnings(r, t, d, p, m, after)
            net = income - price(r, s, a) - fee
            gain = advantage(r, t, d, p, w, after) - now
            gain += 0.14 * w["cash"] * net + 0.08
            if policy == "amenity" and r.cards[a.card].category == "Amenity":
                gain += 1.2
            if policy == "raid" and a.mode == "challenge":
                gain += 2.0
            if wallet + net < reserve and s.round == 2:
                gain -= (0.3 + 0.5 * s.strikes) * w["safety"]
        if gain > score:
            best, score = a, gain
    return best


def consider_sale(
    r: Rules, s: State, d: Design, p: str, a: Action, fee: int, m: Month
) -> tuple[State, Data]:
    """Consider buying the contested piece before taking the normal turn."""
    if len(a.returns) != 1 or available(d, s, p, m.spent) < 1:
        return s, {}
    view = visible(s, p)
    plan = clone(view)
    install(r, plan, p, a)
    replaced = board(r, plan, d)
    quote = alternative(r, view, d, a, fee, replaced)
    if not quote:
        return s, {}
    q, k, amount, sold = quote
    budget = fee + price(r, view, a)
    offer = dict(
        seller=q,
        buyer=p,
        item=k,
        room=a.room,
        amount=amount,
        budget=budget,
        planned=a.card,
        accepted=False,
    )
    if amount > budget or amount > view.players[p].cash:
        return s, offer
    w = r.scenario["planner"]["profiles"][p]["weights"]
    view.installed = {**view.installed, k: (p, a.room)}
    if advantage(r, view, d, p, w, sold) < advantage(r, plan, d, p, w, replaced):
        return s, offer
    t = title_sale(r, s, d, m.spent, q, p, k, amount, (q, p))
    old = board(r, s, d)
    offer.update(
        accepted=True,
        before=old.points,
        after=sold.points,
        full=a.room in sold.full,
        was=old.leaders.get(a.room),
        now=sold.leaders.get(a.room),
    )
    return t, offer


def plan_turn(
    r: Rules, s: State, d: Design, p: str, m: Month, tactics: dict[str, str]
) -> tuple[Action, int]:
    a = choose(r, s, d, p, m, tactics.get(p, "normal"))
    return space(r, s, d, p, a, m, tactics) if r.scenario.get("ask_space") else (a, 0)


def turn(
    r: Rules, s: State, d: Design, m: Month, tactics: dict[str, str]
) -> tuple[State, Data]:
    p = s.active
    if not p:
        raise ValueError("No player turn")
    a, fee = plan_turn(r, s, d, p, m, tactics)
    offer: Data = {}
    if r.scenario.get("market_probe") in TITLE and a.returns:
        s, offer = consider_sale(r, s, d, p, a, fee, m)
        if offer.get("accepted"):
            a, fee = plan_turn(r, s, d, p, m, tactics)
    t, info = execute_turn(r, s, d, p, a, fee, m, tactics)
    if offer:
        info["title_offer"] = offer
    return t, info


def execute_turn(
    r: Rules,
    s: State,
    d: Design,
    p: str,
    a: Action,
    fee: int,
    m: Month,
    tactics: dict[str, str],
) -> tuple[State, Data]:
    if thematic(r) and a.kind == "Draw":
        visit = visit_choice(r, s, d, p, m, tactics, True)
        if k := visit.get("item"):
            effect = reward(
                r, s, p, k, d.uplift * int(s.installed[k][1] in board(r, s, d).full)
            )
            if effect.draws > 1 or effect.cash > visit["fee"]:
                t = use(r, s, d, p, k, visit["fee"], m.spent, m.used, visit)
                return advance(t, p), dict(player=p, action="Use", card=k, visit=visit)
    t = stage(r, s, d, a, m.spent, a.approvals, fee)
    info: Data = dict(
        player=p,
        fee=fee,
        action=a.kind,
        card=a.card,
        room=a.room,
        mode=a.mode,
        returns=a.returns,
    )
    if a.kind == "Draw":
        info["card"] = t.players[p].hand[-1]
    if a.kind == "Play":
        visit = visit_choice(r, t, d, p, m, tactics)
        info["cost"] = price(r, s, a)
        info["visit"] = visit
        if k := visit.get("item"):
            t = use(r, t, d, p, k, visit["fee"], m.spent, m.used, visit)
    return t, info


def space(
    r: Rules, s: State, d: Design, p: str, a: Action, m: Month, tactics: dict[str, str]
) -> tuple[Action, int]:
    """When a challenge is credible, first let the owner quote a buyout."""
    if a.approvals:
        t = clone(s)
        install(r, t, p, a)
        fee = quote_space(r, a, board(r, s, d), board(r, t, d), s)
        if fee is None:
            raise ValueError("Owner declined the space request")
        return a, fee
    if a.mode != "challenge" or tactics.get(p) == "solo":
        return a, 0
    q = next(s.installed[i][0] for i in a.returns if s.installed[i][0] != p)
    if tactics.get(q) in ("solo", "deny"):
        return a, 0
    alternative = next(
        (
            b
            for b in legal(r, s, d, m.spent)
            if b.mode == "agreed"
            and b.room == a.room
            and b.card == a.card
            and b.returns == a.returns
            and b.approvals == (q,)
        ),
        None,
    )
    if alternative is None:
        return a, 0
    b = board(r, s, d)
    ask = 1 + int(b.points[p] >= b.points[q]) + int(b.points[p] >= d.target - 2)
    if ask > d.challenge or (ask == d.challenge and b.points[q] >= b.points[p]):
        return a, 0
    return alternative, ask
