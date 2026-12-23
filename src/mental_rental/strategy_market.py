"""Translate private inventory and public demand into comparable trade outcomes."""

from dataclasses import dataclass
from .engine import eligible, score, owned
from .model import Data, Rules, State
from .strategy import utility
from . import pricing_policy as pricing
from .territory import control, slots


@dataclass(frozen=True)
class Prospect:
    points: float
    usable: bool
    access: bool
    ready: bool


@dataclass(frozen=True)
class MarketView:
    actor: str
    weights: dict[str, float]
    prospects: dict[tuple[str, str], Prospect]
    scores: dict[str, int]
    floor: int
    delayed: bool
    paid: dict[str, int]
    alternatives: dict[str, int]
    actions: dict[str, int]
    responses: dict[str, int]
    board: pricing.Public | None = None
    furniture_offers: tuple[tuple[str, str], ...] = ()
    cash_exchanges: tuple[tuple[str, int], ...] = ()


def learn(r: Rules, s: State, kind: str, offer: Data) -> None:
    """Update only the seller's experience of this buyer, after an actual reply."""
    seller = offer["initiator"]
    if seller not in r.scenario["planner"].get("profiles", {}):
        return
    buyer = offer["terms"][0]["target"]
    if kind == "TRADE_COMMITTED":
        outcome = 1 if offer["revision"] == 1 else 0
    elif kind == "OFFER_REJECTED" and offer["revision"] == 1:
        outcome = -1
    else:
        return
    record = s.memory.setdefault("responses", {}).setdefault(seller, {})
    record[buyer] = max(-3, min(3, record.get(buyer, 0) + outcome))


def prospect(
    r: Rules, s: State, q: str, k: str, space: dict[str, int], tokens: int
) -> Prospect:
    """Could the visible board use this item? No rival hand or deck lookup."""
    c = r.cards[k]
    wallet = s.players[q]
    later = s.month < r.config["lease_months"]
    left = s.actions[q]
    if c.goal:
        room = c.effect.get("room")
        access = bool(
            room and control(r, s, room) == q and (later or room not in s.spent_keys)
        )
        ready = eligible(r, s, q, k)
        return Prospect(
            c.vp * (1 if ready else 0.28 if later else 0),
            ready or access,
            access,
            ready,
        )
    places = [
        t
        for t in c.rooms
        if space[t] >= c.slots and (r.rooms[t].tag != "Bedroom" or t == wallet.room)
    ]
    usable = bool(places and tokens and (later or left))
    access = any(t in r.scenario["jobs"]["shifts"] for t in places)
    return Prospect(c.vp if usable else 0, usable, access, False)


def observe_market(r: Rules, s: State, p: str, w: dict[str, float]) -> MarketView:
    items = set(s.players[p].hand)
    pending = s.talk.get("pending")
    if pending and p in pending["participants"]:
        items.add(pending["terms"][0]["value"])
    space = {t: x.slots - sum(slots(r, s, t).values()) for t, x in r.rooms.items()}
    prospects = {}
    for q in s.order:
        tokens = r.config["ownership_tokens_per_player"] - len(owned(s, q))
        for k in sorted(items):
            prospects[q, k] = prospect(r, s, q, k, space, tokens)
    best = max(
        (r.cards[k].vp for k in s.players[p].hand if prospects[p, k].ready), default=0
    )
    held = {
        k: r.cards[k].vp
        for k in s.players[p].hand
        if r.cards[k].rooms and prospects[p, k].usable
    }
    alternatives = {
        k: max((v for j, v in held.items() if j != k), default=0) for k in items
    }
    return MarketView(
        p,
        w,
        prospects,
        {q: score(r, s, q) for q in s.order},
        best,
        bool(not s.active and r.scenario["table"].get("rent_hand")),
        dict(s.memory.get("purchases", {}).get(p, {})),
        alternatives,
        s.actions.copy(),
        dict(s.memory.get("responses", {}).get(p, {})),
        pricing.observe(r, s, space) if pricing.enabled(r) else None,
        tuple(
            (seller, buyer)
            for seller, buyers in sorted(s.memory.get("furniture_offers", {}).items())
            for buyer in sorted(buyers)
            if p in (seller, buyer)
        ),
        tuple(sorted(s.memory.get("cash_exchanges", {}).get(p, {}).items())),
    )


def estimate(r: Rules, m: MarketView, q: str, k: str, months: int, spare: int) -> int:
    """A base ask from public fit and the alternative of drawing blind."""
    c = r.cards[k]
    use = m.prospects[q, k]
    if not use.usable or (c.goal and m.delayed and months == 1):
        return 0
    if m.board and not c.goal:
        return seller_ask(r, m, q, k, months)
    ready = use.ready and spare >= c.goal.get("min_cash", 0) + 1
    if c.goal and not (ready or use.access):
        return 0
    if not c.goal:
        cfg = r.scenario["negotiation"]
        installation = c.price * cfg["dollar"] / 2 + c.slots * cfg["slot"]
        if c.vp * cfg["vp"] <= installation + cfg["vp"] * 0.7:
            return 0
        if months == 1:
            spare = min(
                spare,
                spare + max(0, m.actions[q] - 1) * r.config["work_wage"] - c.price,
            )
    face = c.vp if ready else max(1, round(use.points - c.price / 2))
    if c.goal and use.access:
        face = max(face, c.effect["amount"] // r.config["player_count"])
    urgency = int(ready or m.scores[q] > m.scores[m.actor])
    # A repeat full-price buyer can be asked for more. Soften after refusals.
    reputation = m.responses.get(q, 0)
    adjust = round(reputation * m.weights["trade"] / 4)
    return min(
        spare, r.scenario["negotiation"]["max_price"], max(1, face + urgency + adjust)
    )


def private_value(
    r: Rules, m: MarketView, k: str, months: int, buying: bool, spare: int, other: str
) -> Data:
    """Keep option and effect values mutually exclusive. Do not count both uses."""
    c = r.cards[k]
    cfg = r.scenario["negotiation"]
    fit = m.prospects[m.actor, k]
    w = m.weights
    if not c.goal:
        if not fit.usable:
            return {"no available space": 0}
        if (
            buying
            and months == 1
            and spare + max(0, m.actions[m.actor] - 1) * r.config["work_wage"] < c.price
        ):
            return {"cannot fund before expiry": 0}
        opportunity = max(0.55, 0.45 * m.alternatives[k])
        return {
            "action or best alternative": -round(opportunity * cfg["vp"]),
            "furnishing": round(utility(w, progress=c.vp * cfg["vp"])),
            "installation": -round(
                (c.price * cfg["dollar"] / 2 + c.slots * cfg["slot"]) * w["cash"]
            ),
            "shared access": round(w["position"] * cfg["slot"] * fit.access),
        }
    points = fit.points
    if buying and months == 1:
        points = max(0, points - m.floor)
        if m.delayed or spare < c.goal.get("min_cash", 0):
            return {"cannot score before expiry": 0}
    goal = points * cfg["vp"] * w["options"]
    effect = 0.0
    if fit.access and (not m.delayed or not buying):
        effect = (
            max(0, c.effect["amount"] - r.config["work_wage"])
            * cfg["dollar"]
            * w["cash"]
        )
    resale = 0.0
    if months > 1 and buying:
        demand = any(
            use.ready
            for (q, j), use in m.prospects.items()
            if j == k and q not in (m.actor, other)
        )
        if demand:
            resale = (c.vp - 1) * cfg["dollar"] * w["trade"]
    return {
        "scoring option": round(goal),
        "effect over scoring": round(max(0, effect - goal)),
        "resale over own use": round(max(0, resale - max(goal, effect))),
    }


def seller_ask(r: Rules, m: MarketView, q: str, k: str, months: int) -> int:
    """Price the card against what this specific buyer could do with it."""
    board = m.board
    if board is None:
        raise ValueError("Missing public pricing inputs")
    use = pricing.forecast(r, board, q, k, m.actions[q], months, 1)
    if not use:
        return 0
    cfg = r.scenario["negotiation"]
    spare = board.spare[m.actor]
    keep = sum(private_value(r, m, k, months, False, spare, q).values())
    cash = pricing.liquidity(r, spare) * cfg["dollar"] * m.weights["cash"]
    relief = max(0, -spare) * cfg["shortfall"] * m.weights["safety"]
    cost = max(0, keep - relief) / cash if cash else 0.0
    adjustment = round(m.responses.get(q, 0) * m.weights["trade"] / 4)
    cap = min(cfg["max_price"], use.ceiling)
    ask = pricing.split_surplus(cost, use.value, cap, adjustment)
    if ask > 1:
        # A higher quote can force a shift and consume the last opportunity to use a key.
        revised = pricing.forecast(r, board, q, k, m.actions[q], months, ask)
        if not revised:
            return 0
        ask = min(ask, pricing.split_surplus(cost, revised.value, cap, adjustment))
    return ask


def rival_gain(
    r: Rules, m: MarketView, q: str, k: str, price: int, months: int, spare: int
) -> tuple[float, Data]:
    c = r.cards[k]
    if not m.board or c.goal:
        return exposure(r, m, q, k, months, spare), {}
    use = pricing.forecast(r, m.board, q, k, m.actions[q], months, price)
    if not use:
        return 0.0, {}
    possible = m.scores[q] + c.vp
    target = r.config["victory_target"]
    threat = possible >= target or (months == 1 and possible >= max(m.scores.values()))
    benefit = max(0.0, use.value - price)
    # Retain the original public lead risk. Only charge the larger of the two
    # estimates, as the same points also contribute to the financial surplus.
    baseline = exposure(r, m, q, k, months, spare)
    loss = float(target) if threat else max(baseline, benefit * possible / target)
    return loss, dict(
        buyer_use=dict(
            room=use.room,
            installation=use.setup,
            shifts_needed=use.work,
            extra_income=use.extra_income,
            value=round(use.value, 2),
            surplus=round(use.value - price, 2),
            finish_risk=threat,
        )
    )


def exposure(r: Rules, m: MarketView, q: str, k: str, months: int, spare: int) -> float:
    """The buyer may save an action, or finish the game before I can reply."""
    c = r.cards[k]
    fit = m.prospects[q, k]
    if not fit.usable:
        return 0.0
    ready = fit.ready and spare >= c.goal.get("min_cash", 0)
    if not c.goal:
        ready = months > 1 or spare >= c.price
    possible = m.scores[q] + c.vp
    if ready and (
        possible >= r.config["victory_target"]
        or (months == 1 and possible >= max(m.scores.values()))
    ):
        return float(r.config["victory_target"])
    lead = max(0, m.scores[q] - m.scores[m.actor])
    return 0.35 + 0.15 * min(4, lead) + 0.5 * ready


def assess(
    r: Rules,
    m: MarketView,
    q: str,
    k: str,
    months: int,
    wallets: dict[str, tuple[int, int]],
    price: int,
    selling: bool,
    relation: int,
) -> Data:
    """A positive estimate beats keeping the current position. Reprice every counter."""
    cfg = r.scenario["negotiation"]
    cash, rent = wallets[m.actor]
    other, due = wallets[q]
    change = price if selling else -price
    after = cash + change
    parts = private_value(r, m, k, months, not selling, after - rent, q)
    item = max(0, sum(parts.values()))
    gap = max(0, rent - cash) - max(0, rent - after)
    danger, detail = (
        rival_gain(r, m, q, k, price, months, other - price - due)
        if selling
        else (0.0, {})
    )
    # Cash sitting idle is worth less than a dollar that unlocks a move.
    surplus = max(0, cash - rent)
    liquidity = pricing.liquidity(r, surplus)
    dollar = cfg["dollar"]
    impacts = dict(
        cash=liquidity * change * dollar,
        competition=-danger * dollar,
        safety=gap * cfg["shortfall"],
        trust=min(1, relation) * 0.16 * dollar,
        trade=0.25 * min(dollar * gap, dollar) if selling else 0.12 * min(item, dollar),
    )
    gain = round(utility(m.weights, **impacts))
    before = item if selling else 0
    result = gain + (0 if selling else item)
    threshold = cfg["threshold"]
    if selling and price < m.paid.get(k, 0) and gap == 0:
        threshold += round((m.paid[k] - price) * dollar * m.weights["trade"])
    return dict(
        cash=cash,
        projected=after,
        rent=rent,
        item_value=item,
        components=parts,
        before=before,
        after=result,
        delta=result - before,
        threshold=threshold,
        rent_effect=round(impacts["safety"] * m.weights["safety"]),
        signals={key: round(n * m.weights[key], 2) for key, n in impacts.items()},
        unknowns=["other hands", "future choices"],
        **detail,
    )
