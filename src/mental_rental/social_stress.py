"""Experimental responses to cash furniture sales. These affect only bot choices."""

from dataclasses import replace
from .adaptive_seller import lineup
from .learned_seller import buy_all
from .model import Data, Rules, State
from .strategy_market import MarketView

MARKETS = ("open", "offer", "exchange", "careful")
ATTACKS = ("hold", "bluff", "exit", "return", "buy")
VERSION = "direct-exchanges-v1"


def experiment(r: Rules, market: str, attack: str = "none", seat: str = "") -> Rules:
    seats = ("P1", "P2", "P3", "P4")
    if market not in MARKETS or not (
        (attack == "none" and seat == "") or (attack in ATTACKS and seat in seats)
    ):
        raise ValueError("Choose a market and one valid deviation, or no deviator")
    planner = r.scenario.get("planner", {})
    if any(
        k in planner
        for k in (
            "holders",
            "seller_adaptation",
            "reciprocity",
            "furniture_partners",
            "refuse_furniture",
            "buy_all",
            "social_stress",
            "keep_furniture",
        )
    ):
        raise ValueError("Start with four unmodified pricing sellers")
    if set(planner.get("learned_buyers", {}).get("seats", ())) != set(seats):
        raise ValueError("Expected four learned buyers")
    mix = "".join(
        "H"
        if attack == "hold" and p == seat
        else "R"
        if market == "offer" and not (attack == "bluff" and p == seat)
        else "P"
        for p in seats
    )
    r = lineup(r, mix)
    if attack == "buy":
        r = buy_all(r, seat, counter=False)
    options = dict(
        version=VERSION, market=market, actions={seat: attack} if seat else {}
    )
    planner = dict(r.scenario["planner"], social_stress=options)
    return replace(r, scenario=dict(r.scenario, planner=planner))


def options(r: Rules) -> Data:
    return r.scenario.get("planner", {}).get("social_stress", {})


def policy(r: Rules, p: str) -> str:
    return options(r).get("actions", {}).get(p, "none")


def paused(r: Rules, p: str, months: int) -> bool:
    mode = policy(r, p)
    month = r.config["lease_months"] + 1 - months
    return (mode == "exit" and month >= 7) or (mode == "return" and 5 <= month <= 8)


def record(r: Rules, s: State, kind: str, offer: Data) -> None:
    if kind != "TRADE_COMMITTED" or not options(r):
        return
    item = offer["terms"][0]
    if item["kind"] != "hand" or not r.cards[item["value"]].rooms:
        return
    sender, recipient = item["source"], item["target"]
    for p, q, diff in ((sender, recipient, 1), (recipient, sender, -1)):
        local = s.memory.setdefault("cash_exchanges", {}).setdefault(p, {})
        local[q] = local.get(q, 0) + diff


def approach(r: Rules, v: MarketView, buyer: str) -> bool:
    """A sale received from this partner reopens the relationship."""
    cfg = options(r)
    if not cfg:
        return True
    if cfg["actions"].get(v.actor) == "bluff":
        return (v.actor, buyer) not in v.furniture_offers
    if cfg["market"] not in ("exchange", "careful"):
        return True
    net = dict(v.cash_exchanges)
    balance = net.get(buyer, 0)
    if balance:
        return balance < 0
    return cfg["market"] == "exchange" or not any(n > 0 for n in net.values())
