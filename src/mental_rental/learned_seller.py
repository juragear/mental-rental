"""Estimate seller win effects and buyer responses from the seller's observation."""

from copy import deepcopy
from dataclasses import replace
from math import isfinite
from pathlib import Path

from .model import Data, Rules, read
from .strategy_market import MarketView

VERSION = "seller-outcomes-v1"
HEADS = ("sale", "accept", "counter", "bid")
FIELDS = (
    "price",
    "price_time",
    "price_sq",
    "relief",
    "reserve",
    "spare",
    "setup",
    "points",
    "keep",
    "alternative",
    "shared",
    "ready",
    "time",
    "actions",
    "lead",
    "rival",
    "progress",
    "finish",
    "history",
    "price_points",
    "points_time",
)
PRICE_TERMS = ("price", "relief", "price_time", "price_points", "price_sq")


def price_limit(r: Rules, buyer: tuple[int, int]) -> int:
    """Keep the prior bot's maximum price and buyer rent reserve."""
    cash, rent = buyer
    return max(0, min(r.scenario["negotiation"]["max_price"], cash - rent))


def signals(
    r: Rules,
    m: MarketView,
    buyer: str,
    k: str,
    months: int,
    wallets: dict[str, tuple[int, int]],
    price: int,
) -> dict[str, float]:
    card = r.cards[k]
    seller = m.actor
    if not card.rooms or card.goal or seller == buyer:
        raise ValueError("Expected a furniture seller and a distinct buyer")
    wage = max(1, r.config["work_wage"])
    target = r.config["victory_target"]
    reserve = wallets[seller][0] - wallets[seller][1]
    spare = wallets[buyer][0] - wallets[buyer][1]
    top = max(v for p, v in m.scores.items() if p != seller)
    own = m.prospects[seller, k]
    time = (months - 1 + m.actions[seller] / r.config["rounds_per_month"]) / r.config[
        "lease_months"
    ]
    return dict(
        price=price / wage,
        price_time=price / wage * time,
        price_sq=(price / wage) ** 2,
        relief=min(price, max(0, -reserve)) / wage,
        reserve=reserve / wage,
        spare=spare / wage,
        setup=card.price / wage,
        points=card.vp / target,
        keep=own.points / target,
        alternative=m.alternatives[k] / target,
        shared=float(m.prospects[buyer, k].access),
        ready=m.floor / target,
        time=time,
        actions=m.actions[buyer] / r.config["rounds_per_month"],
        lead=(m.scores[seller] - top) / target,
        rival=(m.scores[buyer] - top) / target,
        progress=m.scores[seller] / target,
        finish=float(m.scores[buyer] + card.vp >= target),
        history=float(m.responses.get(buyer, 0)),
        price_points=price / wage * card.vp / target,
        points_time=card.vp / target * time,
    )


def validate_seller(model: Data) -> None:
    if not isinstance(model, dict) or set(model) != {
        "version",
        "training_hash",
        "heads",
    }:
        raise ValueError("Invalid seller model")
    heads = model["heads"]
    if (
        model["version"] != VERSION
        or not isinstance(heads, dict)
        or set(heads) != set(HEADS)
    ):
        raise ValueError("Unknown version or prediction targets")
    code = model["training_hash"]
    if (
        not isinstance(code, str)
        or len(code) != 64
        or any(c not in "0123456789abcdef" for c in code)
    ):
        raise ValueError("Invalid training data digest")
    for fit in heads.values():
        if not isinstance(fit, dict) or set(fit) != set(FIELDS) | {"intercept"}:
            raise ValueError("Unsupported seller features")
        if any(type(v) not in (float, int) or not isfinite(v) for v in fit.values()):
            raise ValueError("Expected finite coefficients")
    if any(heads["sale"][k] < 0 for k in PRICE_TERMS):
        raise ValueError(
            "A higher price cannot reduce the seller's value for a completed deal"
        )


def load_seller(path: Path) -> Data:
    model = read(path)
    validate_seller(model)
    return model


def enable_sellers(
    r: Rules, model: Data, seats: list[str], *, pricing_only: bool = False
) -> Rules:
    """Use the existing pricing planner to shortlist the trades a seat would propose."""
    validate_seller(model)
    cfg = r.scenario.get("planner", {})
    if (
        not seats
        or len(set(seats)) != len(seats)
        or not set(seats) <= cfg.get("profiles", {}).keys()
    ):
        raise ValueError("Expected distinct seller strategy seats")
    if (
        r.scenario.get("table", {}).get("edition") not in (3, 4)
        or cfg.get("furniture_pricing") != "surplus-v1"
    ):
        raise ValueError("Learned sellers require a compatible buyer-pricing baseline")
    learned: Data = dict(seats=sorted(seats), model=deepcopy(model))
    if type(pricing_only) is not bool:
        raise ValueError("Expected a seller pricing mode")
    if pricing_only:
        learned["pricing_only"] = True
    planner = dict(cfg, learned_sellers=learned)
    return replace(r, scenario=dict(r.scenario, planner=planner))


def buy_all(r: Rules, seat: str, *, counter: bool) -> Rules:
    """Matched controls. Change only this seat's response to furniture asks."""
    cfg = r.scenario.get("planner", {})
    if type(counter) is not bool or seat not in cfg.get("learned_buyers", {}).get(
        "seats", ()
    ):
        raise ValueError("Choose a learned buyer and an explicit haggling option")
    planner = dict(cfg, buy_all=dict(seat=seat, counter=counter))
    return replace(r, scenario=dict(r.scenario, planner=planner))


def seller_model(r: Rules, p: str) -> Data | None:
    cfg = r.scenario.get("planner", {}).get("learned_sellers", {})
    return cfg["model"] if p in cfg.get("seats", ()) else None


def linear(head: Data, x: dict[str, float]) -> float:
    value = head["intercept"] + sum(head[k] * x[k] for k in FIELDS)
    if not isfinite(value):
        raise ValueError("Invalid seller prediction")
    return max(-1.0, min(1.0, value))


def settlement_gain(model: Data, x: dict[str, float]) -> float:
    return round(linear(model["heads"]["sale"], x), 10)


def price_menu(
    model: Data, observations: list[dict[str, float]], margins: list[int] | None = None
) -> list[Data]:
    """Prices start at $1. A declined offer has no immediate sale value."""
    heads = model["heads"]
    if margins is not None and len(margins) != len(observations):
        raise ValueError("Supply one strategy margin per price")
    menu: list[Data] = []
    for price, x in enumerate(observations, 1):
        accept = max(0.0, linear(heads["accept"], x))
        counter = max(0.0, linear(heads["counter"], x)) if price > 1 else 0.0
        mass = max(1.0, accept + counter)
        accept, counter = accept / mass, counter / mass
        gain = settlement_gain(model, x) if margins is None else margins[price - 1]
        bid = 0
        expected = accept * gain
        if counter:
            bid = min(price - 1, max(1, round(price * linear(heads["bid"], x))))
            expected += counter * max(0.0, menu[bid - 1]["gain"])
        menu.append(
            dict(
                price=price,
                gain=gain,
                accept=round(accept, 6),
                counter=round(counter, 6),
                bid=bid,
                expected=round(expected, 10),
            )
        )
    return menu


def recommend(
    model: Data, observations: list[dict[str, float]], margins: list[int] | None = None
) -> tuple[int, list[Data]]:
    menu = price_menu(model, observations, margins)
    # Preserve the item when even the best quote has no estimated upside.
    best = max(menu, key=lambda row: row["expected"], default=None)
    return (best["price"] if best and best["expected"] > 0 else 0), menu
