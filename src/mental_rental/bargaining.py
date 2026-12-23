"""A small deterministic, private-hand pricing experiment for the reduced deck."""

from .social import adaptive, smart, trust, trade_history
from .profiles import weights
from .strategy_market import MarketView, observe_market, estimate, assess, learn
from .market_bots import Outlook, acquisition, bid_limit, outlook, price_target
from .opportunity_bots import (
    Market,
    appraisal,
    market,
    purchase,
    counter_for_margin,
    patient_sale,
)

from copy import deepcopy
from dataclasses import dataclass
from .jobs import tactic
from .pricing import estimates
from .engine import owned, slots, control, eligible, score
from .model import Data, Rules, State, integer
from .negotiation import Term, propose, next_party, respond, commit
from .ledger import Writer
from .learned_market import features, predict
from . import learned_seller as selling
from . import adaptive_seller, reciprocity
from . import social_stress, bluffing


@dataclass(frozen=True)
class View:
    actor: str
    hand: tuple[str, ...]
    balances: dict[str, tuple[int, int]]
    space: dict[str, int]
    months: int
    tokens: int
    usable: dict[str, set[str]]
    history: Data | None = None
    ties: dict[str, int] | None = None
    left: int = 0
    controllers: dict[str, str | None] | None = None
    live: tuple[str, ...] = ()
    prices: dict[str, Data] | None = None
    demand: dict[tuple[str, str], int] | None = None
    info: Outlook | None = None
    trading: Market | None = None
    strategy: MarketView | None = None


def demand(
    r: Rules, s: State, p: str, info: Outlook | None = None
) -> dict[tuple[str, str], int] | None:
    """Public reasons to pitch. A zero quote means walk away, never a game restriction."""
    if not r.scenario.get("balance", {}).get("selective"):
        return None
    if (
        r.scenario.get("table", {}).get("rent_hand")
        and not s.active
        and s.month == r.config["lease_months"]
    ):
        return {}
    focus = r.scenario["balance"].get("focus", False)
    quotes = {}
    for q in s.order:
        if q == p:
            continue
        spare = s.players[q].cash - s.players[q].rent
        rival = info.points[q] if info else score(r, s, q)
        for k in s.players[p].hand:
            c = r.cards[k]
            ready = bool(c.goal) and eligible(r, s, q, k)
            if focus and c.goal.get("min_cash", 0) > spare - 1:
                ready = False
            if rival + c.vp >= r.config["victory_target"] and (ready or not c.goal):
                continue
            if c.goal:
                key = c.effect.get("room")
                fit = key and control(r, s, key) == q
                if not (ready or fit or (not focus and spare >= 3)):
                    continue
                if eligible(r, s, p, k):
                    continue
                if ready and r.scenario["balance"].get("outlook"):
                    if (
                        s.players[p].cash >= s.players[p].rent
                        and not fit
                        and s.month < r.config["lease_months"]
                    ):
                        continue
                floor = c.vp if ready else 1
            else:
                if s.month == r.config["lease_months"] and not s.actions[q]:
                    continue
                cfg = r.scenario["negotiation"]
                appeal = (
                    c.vp * cfg["vp"]
                    - c.price * cfg["dollar"] // 2
                    - c.slots * cfg["slot"]
                )
                if focus and (c.vp == 1 or appeal <= cfg["dollar"]):
                    continue
                floor = 1
            if info:
                months = r.config["lease_months"] - s.month + 1
                floor = price_target(r, info, p, q, k, months, spare, floor, ready)
            if spare >= floor > 0:
                quotes[q, k] = floor
    return quotes


def opportunity_prices(r: Rules, s: State, p: str) -> dict[str, Data]:
    prices = estimates(r, s, p)
    if not r.scenario.get("open_trading"):
        return prices
    cfg = r.scenario["negotiation"]
    for k, c in r.cards.items():
        if not c.goal or k in prices:
            continue
        # Public card definitions and this seat's goal progress only.
        ready = eligible(r, s, p, k)
        value = cfg["vp"] * c.vp
        future = (
            value
            if ready
            else (
                0
                if s.month == r.config["lease_months"] and not s.actions[p]
                else value // 3
            )
        )
        free = r.scenario["household"]["event_tokens"][c.id] == 0
        effect = (
            cfg["dollar"] if free and s.actions[p] and tactic(r, p) != "bank" else 0
        )
        prices[k] = {"future goal": future, "effect premium": max(0, effect - future)}
    if r.scenario.get("balance", {}).get("selective"):
        for k, parts in prices.items():
            if k in s.players[p].hand and s.month < r.config["lease_months"]:
                goal = r.cards[k].vp * cfg["vp"]
                option = goal * 2 // 3
                if r.scenario["balance"].get("patient"):
                    option = goal
                parts["keep options open"] = max(0, option - sum(parts.values()))
    return prices


def observe(r: Rules, s: State, p: str) -> View:
    if w := weights(r, p):
        return View(
            p,
            tuple(s.players[p].hand),
            {q: (v.cash, v.rent) for q, v in s.players.items()},
            {},
            r.config["lease_months"] - s.month + 1,
            0,
            {},
            {k: v for k, v in s.memory.get("market", {}).items() if k.startswith(p)},
            {q: trust(s, p, q) for q in s.order},
            s.actions[p],
            strategy=observe_market(r, s, p, w),
        )
    return legacy_view(r, s, p)


def legacy_view(r: Rules, s: State, p: str) -> View:
    space = {
        k: room.slots - sum(slots(r, s, k).values())
        for k, room in r.rooms.items()
        if room.tag != "Bedroom" or s.players[p].room == k
    }
    available = {
        room: x.slots - sum(slots(r, s, room).values()) for room, x in r.rooms.items()
    }
    usable = {
        q: {
            k
            for k in s.players[p].hand
            if any(
                available[t] >= r.cards[k].slots
                and (r.rooms[t].tag != "Bedroom" or t == s.players[q].room)
                for t in r.cards[k].rooms
            )
        }
        for q in s.order
        if len(owned(s, q)) < r.config["ownership_tokens_per_player"]
    }
    info = outlook(r, s, p) if adaptive(r, p) else None
    return View(
        p,
        tuple(s.players[p].hand),
        {q: (s.players[q].cash, s.players[q].rent) for q in s.order},
        space,
        r.config["lease_months"] - s.month + 1,
        r.config["ownership_tokens_per_player"] - len(owned(s, p)),
        usable,
        {k: v for k, v in s.memory.get("market", {}).items() if k.startswith(p)}
        if smart(r, p)
        else None,
        {q: trust(s, p, q) for q in s.order} if smart(r, p) else None,
        s.actions.get(p, 0),
        {room: control(r, s, room) for room in r.scenario["jobs"]["shifts"]}
        if "jobs" in r.scenario
        else None,
        tuple(
            k
            for k in s.players[p].hand
            if r.cards[k].effect["op"] == "contract" and eligible(r, s, p, k)
        ),
        opportunity_prices(r, s, p),
        demand(r, s, p, info),
        info,
        market(r, s, p),
    )


def value(r: Rules, v: View, k: str) -> Data:
    cfg = r.scenario["negotiation"]
    c = r.cards[k]
    if v.prices and k in v.prices:
        return v.prices[k]
    if c.effect["op"] == "contract":
        owner = (v.controllers or {}).get(c.effect["room"])
        premium = c.effect["amount"] - r.config["work_wage"]
        retain = k in v.live or tactic(r, v.actor) == "hoard"
        return {
            "job income": cfg["dollar"] * (premium if owner == v.actor else 1),
            "bankable goal": cfg["vp"] * c.vp if retain else 0,
        }
    rooms = [room for room in c.rooms if v.space.get(room, 0) >= c.slots]
    if not v.tokens or not rooms:
        return {"no space or tokens": 0}
    goals = [r.cards[i].goal for i in v.hand if r.cards[i].goal]
    fits = any(
        g.get("room") in rooms
        and g.get("type", c.category) == c.category
        or g.get("slots_each") == c.slots
        or g.get("installed_amenities")
        and c.category == "Amenity"
        for g in goals
    )
    income = (
        c.effect.get("amount", 0) * v.months
        if c.effect["op"] in ("income", "work_bonus")
        else 0
    )
    alternatives = sum(i != k and bool(r.cards[i].rooms) for i in v.hand)
    parts = {
        "printed VP": cfg["vp"] * c.vp,
        "goal fit": cfg["goal"] * int(fits),
        "possible income": income * cfg["dollar"],
        "installation": -c.price * cfg["dollar"] // 2,
        "space": -c.slots * cfg["slot"],
        "other cards": -min(3, alternatives) * cfg["alternative"],
    }
    if "powers" in r.scenario and c.category == "Amenity" and not income:
        parts["utility"] = min(3, v.months) * cfg["dollar"]
    if v.history is not None:
        if v.months == 1 and not v.left:
            return {"no turns left": 0}
        parts["goal plan"] = int(fits) * 12
        parts["matching print"] = (
            int(
                ("elegant" not in r.scenario or r.scenario.get("diagnostic") == "decor")
                and c.id == "F03"
                and any(i != k and r.cards[i].id == c.id for i in v.hand)
            )
            * 18
        )
        if v.months <= 2 and c.category == "Amenity":
            parts["late upkeep"] = -income * cfg["dollar"]
    return parts


def evaluate(
    r: Rules, v: View, seller: str, k: str, price: int, buyer: str = ""
) -> Data:
    if v.strategy:
        other = buyer if seller == v.actor else seller
        if other not in v.balances or other == v.actor:
            raise ValueError("Supply both trading partners")
        return assess(
            r,
            v.strategy,
            other,
            k,
            v.months,
            v.balances,
            price,
            seller == v.actor,
            (v.ties or {}).get(other, 0),
        )
    cfg = r.scenario["negotiation"]
    cash, rent = v.balances[v.actor]
    selling = v.actor == seller
    after = cash + price if selling else cash - price
    if selling and v.left and r.scenario.get("balance", {}).get("budget"):
        # I can work before rent. Only count the shortfall a basic shift cannot cover.
        rent = max(0, rent - r.config["work_wage"])
    parts = value(r, v, k)
    if v.info and not selling:
        parts = acquisition(r, v.info, v.actor, k, v.months, after - rent, parts)
    if v.trading and r.cards[k].goal:
        parts = appraisal(r, v.trading, k, seller, selling, parts)
    item = max(0, sum(parts.values()))

    def utility(money: int, holding: bool) -> int:
        return (
            money * cfg["dollar"]
            - max(0, rent - money) * cfg["shortfall"]
            + item * holding
        )

    before_u, after_u = utility(cash, selling), utility(after, not selling)
    return dict(
        cash=cash,
        projected=after,
        rent=rent,
        item_value=item,
        components=parts,
        before=before_u,
        after=after_u,
        delta=after_u - before_u,
        threshold=cfg["threshold"],
        rent_effect=(max(0, rent - cash) - max(0, rent - after)) * cfg["shortfall"],
        unknowns=["other hands", "future installations", "future earnings"],
    )


def sale(a: str, b: str, k: str, price: int) -> tuple[Term, ...]:
    return Term("hand", a, b, k), Term("cash", b, a, price)


def sale_target(r: Rules, v: View, k: str, b: str) -> bool:
    if v.strategy:
        partners = r.scenario["planner"].get("furniture_partners", {}).get(v.actor)
        if r.cards[k].rooms and partners is not None and b not in partners:
            return False
        if r.cards[k].rooms and not reciprocity.willing(r, v.strategy, b):
            return False
        if r.cards[k].rooms and not social_stress.approach(r, v.strategy, b):
            return False
        decks = r.scenario["planner"].get("offer_decks")
        return (decks is None or r.cards[k].deck in decks) and v.strategy.prospects[
            b, k
        ].usable
    if r.scenario.get("open_trading") and r.cards[k].goal:
        return True
    if r.cards[k].effect["op"] == "contract":
        return (v.controllers or {}).get(r.cards[k].effect["room"]) == b
    return k in v.usable.get(b, set())


def opening(r: Rules, v: View, k: str, cash: int, reserve: int) -> int:
    cfg = r.scenario["negotiation"]
    ask = max(1, r.cards[k].vp, reserve // cfg["dollar"] + cfg["markup"])
    if r.cards[k].effect["op"] == "contract":
        if tactic(r, v.actor) == "markup":
            ask = cfg["max_price"]
        elif v.prices:
            # Leave one dollar of room to counter, especially for a ready rival.
            if "deny ready rival goal" in v.prices[k]:
                ask = cfg["max_price"]
            else:
                ask += 1
    return int(min(cash, cfg["max_price"], ask))


def market_ask(r: Rules, v: View, k: str, ask: int) -> int:
    """Estimate a buyer's bid from the printed card, never their private hand."""
    c = r.cards[k]
    cfg = r.scenario["negotiation"]
    if c.goal or not r.scenario.get("table", {}).get("appraise"):
        return ask
    printed = c.vp * cfg["vp"] - c.price * cfg["dollar"] // 2 - c.slots * cfg["slot"]
    # Allow one other furnishing, but don't assume a secret goal match.
    budget = (printed - cfg["alternative"] - cfg["threshold"]) // cfg["dollar"]
    if r.scenario["table"].get("haggle") and ask > budget > 0:
        # Leave room to counter only if I could actually take the expected bid.
        offer = evaluate(r, v, v.actor, k, budget)
        if offer["delta"] >= offer["threshold"]:
            budget += 1
    return int(min(ask, budget))


def quote(r: Rules, v: View, k: str, b: str, cash: int, rent: int) -> int:
    if v.strategy:
        if (v.history or {}).get(v.actor + b + k):
            return 0
        return estimate(r, v.strategy, b, k, v.months, cash - v.balances[b][1])
    if v.trading and r.cards[k].goal:
        if (v.history or {}).get(v.actor + b + k):
            return 0
        return v.trading.asks.get((b, k), 0)
    reserve = max(0, sum(value(r, v, k).values()))
    ask = opening(r, v, k, cash, reserve)
    if v.history is None:
        return ask
    job = r.cards[k].effect["op"] == "contract"
    if (
        not job
        and v.months > 1
        and v.balances[v.actor][0] >= rent
        and reserve > 0
        and r.cards[k].vp >= 3
    ):
        return 0
    last = v.history.get(v.actor + b + k)
    if v.demand is not None:
        if r.scenario["balance"].get("focus") and not r.cards[k].goal:
            if (
                reserve > 0
                and v.balances[v.actor][0] >= rent
                and sum(bool(r.cards[i].rooms) for i in v.hand) < 2
            ):
                return 0
        if last or (b, k) not in v.demand:
            return 0
        limit = cash - rent
        if v.info:
            limit = bid_limit(r, v.info, b, k, v.months, limit)
        ask = market_ask(r, v, k, min(ask, limit))
        return ask if ask >= v.demand[b, k] else 0
    if last:
        ask = min(ask, last[1] - 1)
    return 0 if v.months == 1 and v.left == 1 and cash <= rent else ask


def buyer_rank(v: View, buyer: str, spare: int, price_limit: int) -> int:
    confidence = (v.ties or {}).get(buyer, 0)
    if not v.info:
        return spare + confidence
    # Prefer a solvent buyer behind me over extending the leader's advantage.
    ahead = max(0, v.info.points[buyer] - v.info.points[v.actor])
    return min(spare, price_limit) + confidence - ahead


def held_back(r: Rules, v: View, k: str) -> bool:
    if v.strategy or not r.cards[k].goal or v.trading:
        return False
    kind = tactic(r, v.actor)
    return kind == "bank" or (
        r.cards[k].effect["op"] == "contract"
        and (kind in ("hoard", "hold") or k in v.live)
    )


def search(
    r: Rules, v: View, budget: int, skip: list[str]
) -> tuple[tuple[Term, ...], Data, int] | None:
    if v.actor == r.scenario.get("no_market_seat"):
        return None
    cfg = r.scenario["negotiation"]
    if cfg["terms"] < 2 or cfg["participants"] < 2:
        return None
    inspected = 0
    candidates = []
    for k in sorted(v.hand):
        job = r.cards[k].effect["op"] == "contract"
        if held_back(r, v, k):
            continue
        if (
            not job
            and not r.scenario.get("open_trading")
            and (not r.cards[k].rooms or r.cards[k].effect["op"] == "add_beds")
        ):
            continue
        for b, (cash, rent) in v.balances.items():
            if (
                b == v.actor
                or not sale_target(r, v, k, b)
                or not cash
                or inspected >= budget
                or k + "/" + b in skip
            ):
                continue
            inspected += 1
            ask = quote(r, v, k, b, cash, rent)
            if ask < 1:
                continue
            ev = evaluate(r, v, v.actor, k, ask, b)
            if ev["delta"] >= ev["threshold"]:
                rank = (
                    ev["delta"]
                    if v.strategy
                    else buyer_rank(v, b, cash - rent, cfg["max_price"]),
                    ev["delta"],
                    r.cards[k].vp,
                )
                candidates.append((rank, sale(v.actor, b, k, ask), ev))
    return choose_pitch(r, v, candidates, inspected)


def choose_pitch(
    r: Rules,
    v: View,
    candidates: list[tuple[tuple[int, int, int], tuple[Term, ...], Data]],
    inspected: int,
) -> tuple[tuple[Term, ...], Data, int] | None:
    cfg = r.scenario.get("planner", {}).get("seller_adaptation", {})
    silent = False
    for _, terms, ev in sorted(candidates, key=lambda x: x[0], reverse=True):
        k = str(terms[0].value)
        if silent and r.cards[k].rooms:
            continue
        proposal = reprice(r, v, terms, ev)
        if not proposal:
            continue
        revised, quote = proposal
        if r.cards[k].rooms and v.strategy and v.actor in cfg.get("seats", ()):
            x = adaptive_seller.observations(
                r,
                v.strategy,
                revised[0].target,
                k,
                v.months,
                v.balances,
                int(revised[1].value),
            )
            gain = adaptive_seller.prediction(cfg["model"], x)
            if gain <= 0:
                # Stay out for this opportunity. A different speaker or job may go next.
                silent = True
                continue
            quote["participation"] = dict(win_change=gain)
        return revised, quote, inspected
    return None


def reprice(
    r: Rules, v: View, terms: tuple[Term, ...], ev: Data
) -> tuple[tuple[Term, ...], Data] | None:
    model = selling.seller_model(r, v.actor)
    b, k = terms[0].target, str(terms[0].value)
    planner = r.scenario.get("planner", {})
    if r.cards[k].rooms and (
        planner.get("keep_furniture") == v.actor
        or v.actor in planner.get("holders", ())
        or social_stress.paused(r, v.actor, v.months)
    ):
        return None
    if not model or not v.strategy or not r.cards[k].rooms:
        return terms, ev
    cap = selling.price_limit(r, v.balances[b])
    if social_stress.policy(r, v.actor) == "bluff":
        if not cap:
            return None
        quote = evaluate(r, v, v.actor, k, cap, b)
        quote["firm"] = True
        return sale(v.actor, b, k, cap), quote
    observations = [
        selling.signals(r, v.strategy, b, k, v.months, v.balances, price)
        for price in range(1, cap + 1)
    ]
    margins = None
    if r.scenario["planner"]["learned_sellers"].get("pricing_only"):
        values = [evaluate(r, v, v.actor, k, i, b) for i in range(1, cap + 1)]
        margins = [value["delta"] - value["threshold"] for value in values]
    ask, menu = selling.recommend(model, observations, margins)
    if not ask:
        return None
    quote = evaluate(r, v, v.actor, k, ask, b)
    quote["learned_seller"] = dict(
        original_price=terms[1].value,
        price=ask,
        menu=menu,
        expected=menu[ask - 1]["expected"],
    )
    units = "win_change" if margins is None else "strategy_margin"
    quote["learned_seller"][units] = menu[ask - 1]["gain"]
    return sale(v.actor, b, k, ask), quote


def counter_decision(
    r: Rules, s: State, o: Data, v: View, ev: Data, model: Data
) -> tuple[State, str, Data]:
    if not v.strategy:
        raise ValueError("Expected a strategy seller")
    item, money = o["terms"]
    x = selling.signals(
        r,
        v.strategy,
        item["target"],
        item["value"],
        v.months,
        v.balances,
        money["value"],
    )
    gain = selling.settlement_gain(model, x)
    ev["learned_seller"] = dict(price=money["value"], win_change=gain)
    action, kind = (
        ("accept", "OFFER_ACCEPTED") if gain > 0 else ("reject", "OFFER_REJECTED")
    )
    reason = f"Selling at this counteroffer changes my estimated chance of winning by {100 * gain:+.2f} percentage points"
    return (
        respond(s, v.actor, o["digest"], action),
        kind,
        dict(evaluation=ev, reason=reason),
    )


def decline_reason(r: Rules, p: str, b: str, k: str) -> str:
    if p != b and r.cards[k].rooms and social_stress.policy(r, p) == "bluff":
        return "My asking price is firm."
    if (
        p == b
        and r.cards[k].rooms
        and r.scenario.get("planner", {}).get("refuse_furniture") == p
    ):
        return "I am not buying furniture."
    if p == r.scenario.get("no_market_seat"):
        return "I’m staying out of the card market."
    if p == b and tactic(r, p) == "decline" and r.cards[k].effect["op"] == "contract":
        return "I don't buy jobs."
    return ""


def answer(r: Rules, s: State, p: str, o: Data) -> tuple[State, str, Data]:
    item, money = o["terms"]
    a, b, k = item["source"], item["target"], item["value"]
    price = money["value"]
    view = observe(r, s, p)
    ev = evaluate(r, view, a, k, price, b)
    sig = o["digest"]
    if reason := decline_reason(r, p, b, k):
        return (
            respond(s, p, sig, "reject"),
            "OFFER_REJECTED",
            dict(evaluation=ev, reason=reason),
        )
    model = selling.seller_model(r, p)
    if (
        model
        and p == a
        and o["revision"] > 1
        and r.cards[k].rooms
        and not r.scenario["planner"]["learned_sellers"].get("pricing_only")
    ):
        return counter_decision(r, s, o, view, ev, model)
    if view.ties and not view.strategy:
        ev["threshold"] += max(0, -view.ties[b if p == a else a]) * 3
    if (
        p == a
        and view.trading
        and patient_sale(r)
        and price < view.trading.reserves.get(k, 0)
    ):
        return (
            respond(s, p, sig, "reject"),
            "OFFER_REJECTED",
            dict(evaluation=ev, reason="Below my minimum resale price."),
        )
    # A buyer who can still offer a profitable price may try to keep a dollar.
    haggle = bool(
        (view.strategy or (view.prices and k in view.prices))
        and p != r.scenario.get("no_counter_seat")
        and p == b
        and price > 1
        and s.talk["counters"]
        and s.talk["candidates"]
        and ev["delta"] >= ev["threshold"]
        and (
            ev["delta"]
            < r.scenario["negotiation"]["dollar"]
            * (view.strategy.weights["trade"] if view.strategy else 1)
            or counter_for_margin(view.trading, k, a, price)
        )
        and (view.ties or {}).get(a, 0) <= 0
    )
    return reply(r, s, o, view, ev, haggle)


def reply(
    r: Rules, s: State, o: Data, view: View, ev: Data, haggle: bool
) -> tuple[State, str, Data]:
    """Preserve the counteroffer process. Only replace direct furniture replies."""
    p = view.actor
    accept = ev["delta"] >= ev["threshold"] and not haggle
    reason = "Meets my minimum gain"
    cfg = r.scenario.get("planner", {}).get("learned_buyers", {})
    control = r.scenario.get("planner", {}).get("buy_all", {})
    item, money = o["terms"]
    k = item["value"]
    always = (
        control.get("seat") == p == item["target"]
        and o["revision"] == 1
        and r.cards[k].rooms
    )
    if not accept and (not always or control["counter"]):
        revision = revise(r, s, p, o, view, ev, haggle)
        if revision[1] != "OFFER_REJECTED" or p not in cfg.get("seats", ()):
            return revision
        reason = revision[2]["reason"]
    if always:
        return (
            respond(s, p, o["digest"], "accept"),
            "OFFER_ACCEPTED",
            dict(evaluation=ev, reason="I take every affordable furniture offer."),
        )
    if (
        p in cfg.get("seats", ())
        and view.strategy
        and o["revision"] == 1
        and item["target"] == p
        and r.cards[k].rooms
    ):
        inputs = features(
            r,
            view.strategy,
            item["source"],
            k,
            money["value"],
            view.months,
            view.balances,
        )
        gain = predict(cfg["model"], inputs)
        ev["learned"] = dict(inputs=inputs, win_change=gain, baseline_accept=accept)
        if gain:
            accept = gain > 0
            reason = f"Buying changes my estimated chance of winning by {100 * gain:+.2f} percentage points"
    action, kind = (
        ("accept", "OFFER_ACCEPTED") if accept else ("reject", "OFFER_REJECTED")
    )
    return respond(s, p, o["digest"], action), kind, dict(evaluation=ev, reason=reason)


def revise(
    r: Rules, s: State, p: str, o: Data, view: View, ev: Data, haggle: bool
) -> tuple[State, str, Data]:
    item, money = o["terms"]
    a, b, k = item["source"], item["target"], item["value"]
    price = money["value"]
    sig = o["digest"]
    reason = "Counter limit reached"
    if s.talk["counters"] and p != r.scenario.get("no_counter_seat"):
        reason = "No better affordable price meets my minimum"
        prices = (
            range(price - 1, 0, -1)
            if p == b
            else range(
                price + 1,
                min(view.balances[b][0], r.scenario["negotiation"]["max_price"]) + 1,
            )
        )
        for other in prices:
            if not s.talk["candidates"]:
                reason = "Candidate limit reached"
                break
            s.talk["candidates"] -= 1
            revised = evaluate(r, view, a, k, other, b)
            if not view.strategy:
                revised["threshold"] = ev["threshold"]
            if revised["delta"] >= revised["threshold"]:
                out = propose(r, s, p, sale(a, b, k, other), sig)
                out.talk["counters"] -= 1
                return (
                    out,
                    "COUNTEROFFER_CREATED",
                    dict(
                        evaluation=ev,
                        counter=revised,
                        reason="Keep a dollar of margin on the card"
                        if haggle and (view.trading or view.strategy)
                        else "Keep a dollar of margin on the job"
                        if haggle
                        else "Closest price that meets my minimum",
                    ),
                )
    return (
        respond(s, p, sig, "reject"),
        "OFFER_REJECTED",
        dict(evaluation=ev, reason=reason),
    )


def speakers(r: Rules, s: State) -> list[str]:
    if not r.scenario.get("open_trading"):
        return [s.active] if s.active else []
    # Rotate first refusal. The single-offer budget limits bot chatter only.
    i = (s.month - 1 + s.seat + s.round + int(bool(s.talk.get("combo")))) % len(s.order)
    return s.order[i:] + s.order[:i]


def advance(r: Rules, s: State) -> tuple[State, str, Data] | None:
    cfg = r.scenario["negotiation"]
    if s.status != "running" or (not s.active and not r.scenario.get("open_trading")):
        return None
    o = s.talk.get("pending")
    if not o:
        attempts = s.talk.get("attempts", cfg["attempts"])
        budget = s.talk.get("candidates", cfg["candidates"])
        tried = s.talk.get("tried", [])
        if not attempts or not budget:
            return None
        for speaker in speakers(r, s):
            found = search(r, observe(r, s, speaker), budget, tried)
            if found:
                break
        else:
            return None
        terms, ev, count = found
        terms = bluffing.opening(r, s, speaker, terms, ev)
        out = propose(r, s, speaker, terms)
        out.talk.update(
            attempts=attempts - 1,
            counters=cfg["counters"],
            candidates=budget - count,
            tried=tried + [str(terms[0].value) + "/" + terms[0].target],
        )
        return opening_detail(r, speaker, out, ev)
    p = next_party(s)
    if p:
        return bluffing.adjust(r, s, p, o, answer(r, deepcopy(s), p, o))
    try:
        return (
            commit(r, s, o["digest"]),
            "TRADE_COMMITTED",
            dict(reason="All parties signed. Transfers settled together."),
        )
    except ValueError as error:
        return (
            respond(s, o["initiator"], o["digest"], "close"),
            "TRADE_INVALIDATED",
            dict(reason=str(error)),
        )


def record_trade(r: Rules, out: State, kind: str, offer: Data | None) -> None:
    if "planner" not in r.scenario or not offer:
        return
    trade_history(out, kind, offer)
    reciprocity.record(r, out, kind, offer)
    social_stress.record(r, out, kind, offer)
    learn(r, out, kind, offer)
    planner = r.scenario["planner"]
    if kind == "TRADE_COMMITTED" and (
        "opportunity_market" in planner or "profiles" in planner
    ):
        purchase(r, out, offer)


def negotiate(
    r: Rules,
    s: State,
    rows: list[Data],
    writer: Writer | None,
    *,
    samples: list[tuple[State, State]] | None = None,
) -> State:
    cfg = r.scenario["negotiation"]
    if cfg["policy"] != "hand-sale-v1":
        raise ValueError("Unknown bargaining policy")
    for key, v in cfg.items():
        if key != "policy":
            integer(v, int(key in ("dollar", "max_price")))
    while True:
        step = advance(r, s)
        if not step:
            return s
        out, kind, detail = step
        old = s.talk.get("pending")
        offer = out.talk.get("pending", old)
        actor = next_party(s) if old else out.talk["pending"]["proposer"]
        facts = dict(
            type=kind,
            month=s.month,
            round=s.round,
            actor=actor,
            offer=offer,
            budgets={k: out.talk[k] for k in ("attempts", "candidates", "counters")},
            **detail,
        )
        record_trade(r, out, kind, offer)
        if samples is not None and kind == "OFFER_CREATED":
            samples.append((deepcopy(s), deepcopy(out)))
        if r.scenario.get("open_trading"):
            facts.update(active=s.active, phase="rent" if not s.active else "action")
        rows.append(facts)
        if writer:
            writer.commit(kind, s, out, f"talk/{s.sequence}", facts)
        s = out


def opening_detail(r: Rules, speaker: str, out: State, ev: Data) -> bluffing.Step:
    result: bluffing.Step = (
        out,
        "OFFER_CREATED",
        dict(
            evaluation=ev,
            reason="One offer at my highest affordable price. No counters."
            if ev.get("firm")
            else "Weighed what I keep against predicted acceptances and counteroffers"
            if "learned_seller" in ev
            else "Weighed what I keep against their saved draw and scoring threat"
            if weights(r, speaker)
            else "Weighed spare cash, trust and the points gap"
            if adaptive(r, speaker)
            else "Best rent buffer, then my gain and printed VP",
        ),
    )
    if "ordinary_ask" in ev and r.scenario["bluffing"]["speech"]:
        bluffing.signal(
            out, speaker, "Another buyer is interested. This price is firm.", result[2]
        )
    return result
