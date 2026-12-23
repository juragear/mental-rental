"""Optional furniture participation policy. A seller can keep buying and trading jobs."""

from dataclasses import replace
from copy import deepcopy
from math import isfinite
from .learned_seller import FIELDS as BASE, signals
from .model import Data, Rules, read
from .reciprocity import enable_reciprocity
from .profiles import PRESETS
from .strategy_market import MarketView

VERSION = "offer-or-keep-v2"
FIELDS = (
    *BASE,
    "offered_to_me",
    "approached",
    "sources",
    "asks_out",
    "options",
    "best_gap",
    "unlocks",
    "ready_after",
    "own_actions",
    "delayed",
    "buyer_spare",
    "needs_cash",
    "cash_time",
    "time_gap",
    "price_short",
    "price_rival",
    "public_lead",
    "held_points",
)


def check_seats(r: Rules, seats: list[str]) -> None:
    cfg = r.scenario.get("planner", {})
    if (
        r.scenario.get("table", {}).get("edition") not in (3, 4)
        or not seats
        or len(set(seats)) != len(seats)
        or not set(seats) <= cfg.get("profiles", {}).keys()
    ):
        raise ValueError("Choose distinct strategy seats on tabletop v3 or v4")


def valid_mix(mix: str) -> bool:
    if not isinstance(mix, str) or len(mix) != 4 or set(mix) - set("PHRLDAF"):
        return False
    if "F" in mix:
        return sorted(mix) == list("AAFH")
    return mix.count("D") <= 1 and mix.count("A") != 1


def lineup(r: Rules, mix: str) -> Rules:
    """Layer participation on four pricing-only seats in P1 through P4 order."""
    seats = ["P1", "P2", "P3", "P4"]
    pricing = r.scenario.get("planner", {}).get("learned_sellers", {})
    if not pricing.get("pricing_only") or pricing.get("seats") != seats:
        raise ValueError("Use four pricing-only sellers")
    if not valid_mix(mix):
        raise ValueError("Unknown seller lineup")
    if "D" in mix:
        planner = dict(r.scenario["planner"], refuse_furniture=seats[mix.index("D")])
        r = replace(r, scenario=dict(r.scenario, planner=planner))
        mix = mix.replace("D", "H")
    groups = {
        code: [p for p, c in zip(seats, mix, strict=True) if c == code] for code in mix
    }
    if "A" in groups:
        # A declared trading group. Each seller consults only its own partner list.
        members = groups["A"] + groups.get("F", [])
        partners = {p: sorted(q for q in members if q != p) for p in members}
        planner = dict(r.scenario["planner"], furniture_partners=partners)
        r = replace(r, scenario=dict(r.scenario, planner=planner))
    if "F" in groups:
        groups["H"].extend(groups["F"])
    if "H" in groups:
        r = hold(r, groups["H"])
    if "R" in groups:
        r = enable_reciprocity(r, groups["R"])
    if "L" in groups:
        r = enable(r, groups["L"], read(PRESETS.with_name("seller-v2.json")))
    return r


def hold(r: Rules, seats: list[str]) -> Rules:
    check_seats(r, seats)
    cfg = r.scenario["planner"]
    if set(seats).intersection(cfg.get("seller_adaptation", {}).get("seats", ())):
        raise ValueError("A seller cannot both learn and always hold")
    planner = dict(cfg, holders=sorted(seats))
    return replace(r, scenario=dict(r.scenario, planner=planner))


def validate(model: Data) -> None:
    if not isinstance(model, dict) or set(model) != {
        "version",
        "training_hash",
        "weights",
    }:
        raise ValueError("Expected an offer-or-keep model")
    digest = model["training_hash"]
    if (
        model["version"] != VERSION
        or not isinstance(digest, str)
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("Unknown seller version or data hash")
    weights = model["weights"]
    if not isinstance(weights, dict) or set(weights) != set(FIELDS) | {"intercept"}:
        raise ValueError("Unsupported participation features")
    if any(type(w) not in (int, float) or not isfinite(w) for w in weights.values()):
        raise ValueError("Invalid participation coefficient")


def enable(r: Rules, seats: list[str], model: Data) -> Rules:
    validate(model)
    check_seats(r, seats)
    cfg = r.scenario["planner"]
    pricing = cfg.get("learned_sellers", {})
    if not pricing.get("pricing_only") or not set(seats) <= set(pricing["seats"]):
        raise ValueError("Expected a pricing-only seller at each learning seat")
    if (
        set(seats).intersection(cfg.get("holders", ()))
        or cfg.get("keep_furniture") in seats
    ):
        raise ValueError("A seller cannot both learn and always hold")
    policy = dict(version=VERSION, seats=sorted(seats), model=deepcopy(model))
    return replace(
        r, scenario=dict(r.scenario, planner=dict(cfg, seller_adaptation=policy))
    )


def prediction(model: Data, x: dict[str, float]) -> float:
    weights = model["weights"]
    gain = weights["intercept"] + sum(weights[k] * x[k] for k in FIELDS)
    if not isfinite(gain):
        raise ValueError("Invalid offer estimate")
    return round(min(1.0, max(-1.0, gain)), 10)


def observations(
    r: Rules,
    m: MarketView,
    b: str,
    k: str,
    months: int,
    wallets: dict[str, tuple[int, int]],
    price: int,
) -> dict[str, float]:
    """Own install alternatives and observed two-party history. Never read another hand."""
    x = signals(r, m, b, k, months, wallets, price)
    p = m.actor
    target = r.config["victory_target"]
    cash, rent = wallets[p]
    reserve = cash - rent
    other = [r.cards[j] for j in m.alternatives if j != k and r.cards[j].rooms]
    usable = [c for c in other if c.price <= reserve + price]
    unlock = max((c.vp for c in usable if c.price > reserve), default=0)
    other_points = max((c.vp for c in usable), default=0)
    return dict(
        x,
        offered_to_me=float((b, p) in m.furniture_offers),
        approached=float((p, b) in m.furniture_offers),
        sources=sum(dest == p for _, dest in m.furniture_offers) / (len(wallets) - 1),
        asks_out=sum(src == p for src, _ in m.furniture_offers) / (len(wallets) - 1),
        options=float(len(other)),
        best_gap=(other_points - r.cards[k].vp) / target,
        unlocks=unlock / target,
        ready_after=other_points / target,
        own_actions=m.actions[p] / r.config["rounds_per_month"],
        delayed=float(m.delayed),
        buyer_spare=x["spare"] - x["setup"] - x["price"],
        needs_cash=float(cash < rent),
        cash_time=x["reserve"] * x["time"],
        time_gap=x["time"] * (x["alternative"] - x["keep"]),
        price_short=x["price"] * int(cash < rent),
        price_rival=x["price"] * x["rival"],
        public_lead=(m.scores[p] - m.scores[b]) / target,
        held_points=sum(c.vp for c in other) / target,
    )
