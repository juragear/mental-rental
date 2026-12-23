"""An optional seller who gives new partners a chance to reciprocate."""

from dataclasses import replace

from .model import Data, Rules, State
from .strategy_market import MarketView


def enable_reciprocity(r: Rules, seats: list[str]) -> Rules:
    planner = r.scenario.get("planner", {})
    if (
        not seats
        or len(set(seats)) != len(seats)
        or not set(seats) <= planner.get("profiles", {}).keys()
        or r.scenario.get("table", {}).get("edition") not in (3, 4)
    ):
        raise ValueError("Choose distinct strategy seats on tabletop v3 or v4")
    config = dict(version="direct-offers-v1", seats=sorted(seats))
    updated = dict(planner, reciprocity=config)
    return replace(r, scenario=dict(r.scenario, planner=updated))


def record(r: Rules, s: State, kind: str, offer: Data) -> None:
    """Record pitches once per direction. Only the two parties observe each pair."""
    cfg = r.scenario.get("planner", {})
    if kind != "OFFER_CREATED" or not (
        "reciprocity" in cfg or "seller_adaptation" in cfg or "social_stress" in cfg
    ):
        return
    item = offer["terms"][0]
    if item["kind"] != "hand" or not r.cards[item["value"]].rooms:
        return
    if item["source"] != offer["initiator"]:
        return
    pairs = s.memory.setdefault("furniture_offers", {})
    targets = pairs.setdefault(item["source"], [])
    if item["target"] not in targets:
        targets.append(item["target"])


def willing(r: Rules, v: MarketView, buyer: str) -> bool:
    """Offer once to anyone, then only to housemates who have offered to me."""
    config = r.scenario.get("planner", {}).get("reciprocity", {})
    if v.actor not in config.get("seats", ()):
        return True
    if (v.actor, buyer) not in v.furniture_offers:
        return True
    return (buyer, v.actor) in v.furniture_offers
