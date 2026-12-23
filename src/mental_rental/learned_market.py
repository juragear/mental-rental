"""A buyer's observation. Only dimensionless numbers cross into the learner."""

from copy import deepcopy
from dataclasses import replace
from math import isfinite
from pathlib import Path

from .model import Data, Rules, read
from .strategy_market import MarketView

VERSION = "paired-win-v1"
FIELDS = (
    "price",
    "setup",
    "points",
    "alternative",
    "ready",
    "shared",
    "time",
    "actions",
    "spare",
    "short_after_install",
    "seller_relief",
    "seller_lead",
    "lead",
    "progress",
    "reaches_target",
    "price_time",
    "points_time",
)


def features(
    r: Rules,
    m: MarketView,
    seller: str,
    key: str,
    price: int,
    months: int,
    wallets: dict[str, tuple[int, int]],
) -> dict[str, float]:
    card = r.cards[key]
    if not card.rooms or card.goal or seller == m.actor:
        raise ValueError("Expected a furniture purchase from another seat")
    buyer = m.actor
    wage = max(1, r.config["work_wage"])
    target = r.config["victory_target"]
    cash, rent = wallets[buyer]
    funds, debt = wallets[seller]
    top = max(v for p, v in m.scores.items() if p != buyer)
    spare = cash - rent
    left = m.actions[buyer]
    steps = r.config["rounds_per_month"]
    horizon = (months - 1 + left / steps) / r.config["lease_months"]
    return dict(
        price=price / wage,
        setup=card.price / wage,
        points=card.vp / target,
        alternative=m.alternatives[key] / target,
        ready=m.floor / target,
        shared=float(m.prospects[buyer, key].access),
        time=horizon,
        actions=left / steps,
        spare=spare / wage,
        short_after_install=max(0, price + card.price - spare) / wage,
        seller_relief=min(price, max(0, debt - funds)) / wage,
        seller_lead=(m.scores[seller] - m.scores[buyer]) / target,
        lead=(m.scores[buyer] - top) / target,
        progress=m.scores[buyer] / target,
        reaches_target=float(m.scores[buyer] + card.vp >= target),
        price_time=price / wage * horizon,
        points_time=card.vp / target * horizon,
    )


def validate(model: Data) -> None:
    if not isinstance(model, dict) or set(model) != {
        "version",
        "intercept",
        "weights",
        "training_hash",
    }:
        raise ValueError("Invalid buyer model")
    weights = model["weights"]
    if (
        model["version"] != VERSION
        or not isinstance(weights, dict)
        or set(weights) != set(FIELDS)
    ):
        raise ValueError("Unsupported version or features")
    for v in (model["intercept"], *weights.values()):
        if type(v) not in (float, int) or not isfinite(v):
            raise ValueError("Expected finite coefficients")
    code = model["training_hash"]
    if (
        not isinstance(code, str)
        or len(code) != 64
        or any(c not in "0123456789abcdef" for c in code)
    ):
        raise ValueError("Missing training data digest")


def load_model(path: Path) -> Data:
    model = read(path)
    validate(model)
    return model


def enable_buyers(r: Rules, model: Data, seats: list[str]) -> Rules:
    """Pin the numeric model in the manifest. Training data stays offline."""
    validate(model)
    cfg = r.scenario.get("planner", {})
    profiles = cfg.get("profiles", {})
    if not seats or len(set(seats)) != len(seats) or not set(seats) <= profiles.keys():
        raise ValueError("Select distinct strategy seats for learned buying")
    if r.scenario.get("table", {}).get("edition") not in (3, 4):
        raise ValueError("Missing feature adapter for this edition")
    learned = dict(seats=sorted(seats), model=deepcopy(model))
    planner = dict(cfg, learned_buyers=learned)
    return replace(r, scenario=dict(r.scenario, planner=planner))


def predict(model: Data, inputs: dict[str, float]) -> float:
    """Ridge estimate of the change in win probability from accepting."""
    validate(model)
    if set(inputs) != set(FIELDS):
        raise ValueError("Unexpected buyer observation")
    value = model["intercept"] + sum(inputs[k] * model["weights"][k] for k in FIELDS)
    if not isfinite(value):
        raise ValueError("Invalid buyer prediction")
    return round(max(-1.0, min(1.0, value)), 10)
