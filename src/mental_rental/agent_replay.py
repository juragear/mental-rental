"""Rebuild observer frames from the agent table's public log and committed moves."""

from dataclasses import asdict
import re

from .agent_table import VERSION, command, describe, proposal
from .bedroom_cards import (
    LINK_EDITIONS,
    social_effect,
    EDITIONS,
    LINK_TITLES,
    AGENT_EDITIONS,
    FURNITURE,
    GOALS,
    get_card,
    reward,
)
from .bedrooms import Home, snapshot, stage, start
from .model import Data, canonical
from .hand_limit import resolve, supports_limit
from .variety_print import (
    SOCIAL7_EDITIONS,
    VARIETY_EDITIONS,
    power,
    ALTERNATIVES,
    support_label,
)
from .housemates import BRIEFS, NAMES, VERSION as HOUSEMATES, pledges


def _gain(values: tuple[int, int, int]) -> dict[str, int]:
    vp, cash, draws = values
    return dict(vp=vp, cash=cash, draws=draws)


def _card(key: str, edition: str) -> Data:
    c = get_card(key, edition)
    if edition in VARIETY_EDITIONS:
        extra, when = ALTERNATIVES.get(key, ("", ""))
        support = support_label(key, edition)
        return dict(
            asdict(c),
            **({"support": support} if support else {}),
            places=list(c.places),
            id=key[:3],
            kind="Furniture" if c.slots else "Event",
            recipe="",
            text=power(key, edition),
            alt=extra,
            when=when,
            private=_gain((0, 0, 0)),
            bonus=_gain((0, 0, 0)),
            partner=_gain((0, 0, 0)),
        )
    together = social_effect(key, edition)
    return dict(
        asdict(c),
        places=list(c.places),
        id=key[:3],
        kind="Furniture" if c.slots else "Event",
        private=_gain(reward(c, False, edition)),
        recipe=LINK_TITLES.get(key[:3], "") if edition in LINK_EDITIONS else "",
        partner=_gain(together.partner if together else (0, 0, 0)),
        bonus=_gain(together.bonus if together else (0, 0, 0)),
    )


def catalogue(edition: str) -> Data:
    if edition not in AGENT_EDITIONS:
        raise ValueError("Unknown agent edition")
    return {k: _card(k, edition) for k in FURNITURE + GOALS}


def _frame(
    before: Home,
    after: Home,
    offers: Data,
    kind: str,
    actor: str,
    text: str,
    receipt: Data,
) -> Data:
    state = snapshot(after)
    state["discard"] = after.discard.copy()
    return dict(
        month=before.month,
        turn=before.turn,
        kind=kind,
        actor=actor,
        text=text,
        state=state,
        receipt=receipt,
        offers={k: offer.copy() for k, offer in offers.items()},
    )


def _announcement(s: Home, offers: Data, line: str) -> Data | None:
    actor, _, content = line.partition(" ")
    if actor not in s.seats:
        return None
    if content.startswith("· ") and content[2:].strip():
        return _frame(s, s, offers, "chat", actor, content[2:], {})
    if sale := re.fullmatch(
        r"offers .+ (\S+) for \$(\S+) to anyone until rent\.", content
    ):
        args = ["offer", *sale.groups()]
    elif cancel := re.fullmatch(r"withdraws (\S+)\.", content):
        args = ["cancel", cancel[1]]
    else:
        return None
    # Reuse the CLI's validation, including ownership, price and exact card name.
    if command(dict(state=asdict(s), offers=offers), actor, args) != line:
        raise ValueError("Offer disagrees with its public description")
    return _frame(s, s, offers, args[0], actor, line, {})


def _cover_gap(s: Home, body: Data, gap: int) -> list[Data]:
    """Counterfactuals for the observer. Change one bid and rerun actual settlement."""
    results = []
    for p in s.seats:
        bids = body["bids"].copy()
        bids[p] += gap
        if bids[p] > s.cash[p]:
            continue
        outcome, _ = stage(s, dict(body, bids=bids))
        results.append(
            dict(payer=p, bid=bids[p], cash=outcome.cash, winner=outcome.winner)
        )
    return results


def _commit(
    s: Home, offers: Data, body: Data, line: str, variant: str = ""
) -> tuple[Home, Data]:
    if not isinstance(body, dict) or body.get("type") not in ("turn", "deal", "rent"):
        raise ValueError("Unsupported agent move")
    if body["type"] == "rent" and body.get("promises") != proposal(s):
        raise ValueError("Unexpected rent proposal")
    after, row = resolve(s, body, variant)
    kind = row["type"]
    if kind == "rent" and s.edition in VARIETY_EDITIONS and row["short"]:
        row["cover"] = _cover_gap(s, body, row["short"])
    if kind == "deal":
        requested = dict(seller=row["seller"], amount=row["amount"])
        if row["swap"] or offers.get(row["item"]) != requested:
            raise ValueError("Trade did not match an open offer")
    # A rule note can contain the same punctuation as the chat separator.
    action = describe(row, s.edition)
    text = ""
    if kind == "turn" and line.startswith(action + " · "):
        text = line[len(action + " · ") :]
    elif line != action:
        raise ValueError("Public action disagrees with the engine")
    for k, offer in list(offers.items()):
        if kind == "rent" or k not in after.hands[offer["seller"]]:
            del offers[k]
    actor = row["buyer"] if kind == "deal" else row["player"] if kind == "turn" else ""
    return after, _frame(s, after, offers, kind, actor, text, row)


def _frames(d: Data, seed: int) -> list[Data]:
    s = start(seed, edition=d["state"]["edition"], players=len(d["state"]["hands"]))
    variant = d.get("experiment", "")
    if ("experiment" in d or s.edition in SOCIAL7_EDITIONS) and not supports_limit(
        s.edition, variant
    ):
        raise ValueError("Unsupported experiment")
    offers: Data = {}
    frames = [_frame(s, s, offers, "setup", "", "", {})]
    i = 0
    for entry in d["log"]:
        stamp = f"{s.stamp} "
        if (
            s.status != "running"
            or not isinstance(entry, str)
            or not entry.startswith(stamp)
        ):
            raise ValueError(f"Unexpected log entry at frame {len(frames)}")
        line = entry[len(stamp) :]
        if note := _announcement(s, offers, line):
            frames.append(note)
            continue
        if i >= len(d["moves"]):
            raise ValueError("Logged action has no committed move")
        s, frame = _commit(s, offers, d["moves"][i], line, variant)
        if frame["kind"] == "rent" and s.edition in VARIETY_EDITIONS:
            frame["receipt"]["pledges"] = pledges(
                d["log"][: len(frames) - 1], frame["month"]
            )
        frames.append(frame)
        i += 1
    if i != len(d["moves"]):
        raise ValueError("Unlogged committed move")
    saved = d["state"].copy()
    if s.edition != "initiative":
        saved.setdefault("starter", "")  # Before initiative-1 this field was absent.
    if canonical(asdict(s)) != canonical(saved) or canonical(offers) != canonical(
        d["offers"]
    ):
        raise ValueError("Replay disagrees with the table snapshot")
    return frames


def episode(d: Data) -> Data:
    """Observer sees each hand as dealt, never future draws or unrevealed bids."""
    if not isinstance(d, dict) or d.get("version") != VERSION:
        raise ValueError("Expected an agent table recording")
    if not isinstance(d.get("log"), list) or not isinstance(d.get("moves"), list):
        raise ValueError("Expected a log and committed moves")
    try:
        seed = d["state"]["seed"]
        edition = d["state"]["edition"]
        seats = Home(**d["state"]).seats
        cards = catalogue(edition)
        frames = _frames(d, seed)
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Malformed agent recording") from exc
    return dict(
        seed=seed,
        **(
            {"names": {p: NAMES[p] for p in seats}}
            if edition in VARIETY_EDITIONS
            else {}
        ),
        **(
            {"briefs": {p: BRIEFS[p] for p in seats}}
            if edition in VARIETY_EDITIONS and d.get("profiles") == HOUSEMATES
            else {}
        ),
        **({"experiment": d["experiment"]} if "experiment" in d else {}),
        version=VERSION,
        frames=frames,
        cards=cards,
        edition=EDITIONS[edition],
    )
