"""Offline matched refusal at the final signature of a completed furniture sale."""

from .bargaining import advance, record_trade
from .engine import check, score
from .model import Data, Rules, State
from .negotiation import next_party, respond
from .simulation import play_from


def signature(r: Rules, opening: State, offer: Data) -> State:
    """Reconstruct actual counters using the normal search and budget accounting."""
    first = opening.talk.get("pending")
    if (
        not r.scenario.get("open_trading")
        or not first
        or first["revision"] != 1
        or first["negotiation_id"] != offer["negotiation_id"]
        or len(offer["terms"]) != 2
    ):
        raise ValueError("Expected a matching initial tabletop offer")
    item, cash = offer["terms"]
    if (
        item["kind"] != "hand"
        or cash["kind"] != "cash"
        or not r.cards[item["value"]].rooms
        or (item["source"], item["target"]) != (cash["target"], cash["source"])
    ):
        raise ValueError("Only ordinary furniture sales are supported")
    s = opening
    for _ in range(1, offer["revision"]):
        step = advance(r, s)
        if not step or step[1] != "COUNTEROFFER_CREATED":
            raise ValueError("Counter did not reproduce")
        s, kind, _ = step
        record_trade(r, s, kind, s.talk["pending"])
    if s.talk["pending"] != offer:
        raise ValueError("Final offer did not reproduce")
    return s


def refuse(r: Rules, s: State, offer: Data, expected: State | None = None) -> State:
    """Change only the last reply. Later turns may trade the same copy again."""
    actor = next_party(s)
    step = advance(r, s)
    if not actor or not step or step[1] != "OFFER_ACCEPTED":
        raise ValueError("Expected an accepted offer")
    signed, kind, _ = step
    if expected is not None:
        record_trade(r, signed, kind, offer)
        if play_from(r, signed).final != expected:
            raise ValueError("Accepted continuation failed to reproduce")
    rejected = respond(s, actor, offer["digest"], "reject")
    # The buyer may have inspected candidate prices before giving a direct answer.
    rejected.talk["candidates"] = signed.talk["candidates"]
    record_trade(r, rejected, "OFFER_REJECTED", offer)
    result = play_from(r, rejected).final
    check(r, result)
    return result


def trade_outcome(r: Rules, end: State, item: Data) -> Data:
    row = dict(
        final=end.hash(),
        winner=end.winner or "",
        evicted=int(end.status == "evicted"),
        strikes=end.strikes,
        months=end.month,
    )
    for key, p in [("buyer", item["target"]), ("seller", item["source"])]:
        row[key + "_vp"] = score(r, end, p)
        row[key + "_cash"] = end.players[p].cash
        row[key + "_win"] = int(end.winner == p)
        row[key + "_installed"] = int(
            end.installed.get(item["value"], ("", ""))[0] == p
        )
    return row


def contrast(r: Rules, opening: State, offer: Data, final: State, verify: bool) -> Data:
    state = signature(r, opening, offer)
    other = refuse(r, state, offer, final if verify else None)
    item, cash = offer["terms"]
    row = dict(
        negotiation=offer["negotiation_id"],
        revision=offer["revision"],
        responder=next_party(state),
        sequence=state.sequence,
        prior=state.hash(),
        month=state.month,
        phase="action" if state.active else "rent",
        buyer=item["target"],
        seller=item["source"],
        card=item["value"],
        price=cash["value"],
        ask=opening.talk["pending"]["terms"][1]["value"],
        verified=int(verify),
    )
    for arm, end in (("sale", final), ("refusal", other)):
        row.update({arm + "_" + k: v for k, v in trade_outcome(r, end, item).items()})
    return row
