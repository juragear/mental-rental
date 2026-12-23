"""Bind a strategy to a seat, separate from game rules and hidden state."""

from dataclasses import replace
from .model import ROOT, Rules, read
from .strategy import preferences

PRESETS = ROOT / "data/bots/strategies-v1.json"


def weights(r: Rules, p: str) -> dict[str, float] | None:
    selected: dict[str, float] | None = (
        r.scenario.get("planner", {}).get("profiles", {}).get(p, {}).get("weights")
    )
    return selected


def assign(
    r: Rules, names: dict[str, str], *, offer_decks: tuple[str, ...] | None = None
) -> Rules:
    """Replace profile assignments. Untouched seats keep their original planner."""
    if r.scenario.get("table", {}).get("edition") not in (3, 4):
        raise ValueError("This projection adapter supports tabletop v3 and v4")
    cfg = r.scenario["planner"]
    if not names or not names.keys() <= set(cfg["seats"]):
        raise ValueError("Select planning seats")
    presets = read(PRESETS)
    selected = {}
    for p, name in sorted(names.items()):
        if name not in presets:
            raise ValueError(f"Unknown strategy: {name}")
        if any(r.scenario.get(key, {}).get(p) for key in ("agents", "tactics")):
            raise ValueError("Remove the old persona and tactic for this seat first")
        if p in cfg.get("opportunity_market", {}).get("seats", {}):
            raise ValueError("Choose one strategy per seat")
        selected[p] = dict(name=name, weights=preferences(presets[name]))
    active = set(cfg.get("adaptive", ())) - set(cfg.get("profiles", {}))
    planner = dict(
        cfg,
        version="strategy-v1",
        profiles=selected,
        adaptive=sorted(active.union(selected)),
    )
    planner.pop("offer_decks", None)
    if offer_decks is not None:
        if not set(offer_decks) <= {c.deck for c in r.cards.values()}:
            raise ValueError("Unknown deck for automatic offers")
        planner["offer_decks"] = sorted(set(offer_decks))
    return replace(r, scenario=dict(r.scenario, planner=planner))
