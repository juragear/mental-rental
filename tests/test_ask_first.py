"""Consent is a voluntary alternative when a credible challenge is available."""

from copy import deepcopy

import pytest

from mental_rental.engine import Action, check, legal_actions, submit_turn
from mental_rental.ledger import replay
from mental_rental.model import setup
from mental_rental.simulation import ask_first, simulate
from mental_rental.social import favour
from mental_rental.table import house


def position():
    r = house()
    r.scenario["table"]["ask_first"] = True
    s = setup(r, 42)
    p, q, other, _ = s.order
    piles = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    for k, owner in (("F44#1", q), ("F47#1", other), ("F44#2", p)):
        next(cards for cards in piles if k in cards).remove(k)
        if owner == p:
            s.players[p].hand.append(k)
        else:
            s.installed[k] = owner, "R08"
    s.spent_keys = ["R08"]
    check(r, s)
    a = Action("Play", "F44#2", "R08", mode="challenge", returns=("F44#1",))
    return r, s, p, q, a


def test_advance_offer_leaves_both_players_one_dollar_ahead():
    r, s, p, q, a = position()
    before = deepcopy(s)
    agreed, fee, lines = ask_first(r, s, p, a, legal_actions(r, s, p))
    assert lines and fee == 1 and agreed.approvals == (q,)
    forced = submit_turn(r, s, {}, "force", p, (a, Action("End")))
    actions = (agreed, Action("End"))
    commits = {}
    paid = submit_turn(r, s, commits, "deal", p, actions, (q,), payment=fee)
    assert s == before and forced.installed == paid.installed
    assert paid.spent_keys == forced.spent_keys == ["R08"]
    for who in (p, q):
        assert paid.players[who].cash == forced.players[who].cash + 1
        assert paid.players[who].hand == forced.players[who].hand
    assert paid == submit_turn(r, paid, commits, "deal", p, actions, (q,), payment=fee)
    with pytest.raises(ValueError, match="Changed transaction"):
        submit_turn(r, paid, commits, "deal", p, actions, (q,), payment=2)
    check(r, paid)


@pytest.mark.parametrize(
    "invalid", ["owner", "forced", "old", "funds", "type", "negative"]
)
def test_no_partial_payment_or_forced_sale(invalid):
    r, s, p, q, a = position()
    agreed, fee, _ = ask_first(r, s, p, a, legal_actions(r, s, p))
    if invalid == "old":
        r.scenario["table"].pop("ask_first")
        assert ask_first(r, s, p, a, legal_actions(r, s, p)) == (a, 0, [])
    fee = {"type": True, "funds": s.players[p].cash, "negative": -1}.get(invalid, fee)
    move = a if invalid == "forced" else agreed
    signatures = () if invalid in ("owner", "forced") else (q,)
    before = deepcopy(s)
    commits = {}
    with pytest.raises(ValueError):
        submit_turn(
            r, s, commits, "deal", p, (move, Action("End")), signatures, payment=fee
        )
    assert commits == {} and s == before


def test_decline_is_legal_and_hidden_cards_are_irrelevant():
    r, s, p, q, a = position()
    favour(s, q, p, -1)
    first = ask_first(r, s, p, a, legal_actions(r, s, p))
    assert first[:2] == (a, 0) and "declined" in first[2][1]
    s.players[q].hand.clear()
    assert ask_first(r, s, p, a, legal_actions(r, s, p)) == first


def test_offer_replays_through_the_committed_ledger(tmp_path):
    r = house()
    r.scenario["table"]["ask_first"] = True
    path = tmp_path / "deal.jsonl"
    g = simulate(42, r, ledger=path)
    h = replay(path, r)
    assert h.states[-1].hash() == g.final.hash()
    rows = [t for t in g.turns if t["intent"].get("payment")]
    assert rows and all(
        t["intent"]["mode"] == "agreed" and t["room_talk"] for t in rows
    )
