from copy import deepcopy
from dataclasses import replace
import pytest

from mental_rental.combos import combos
from mental_rental.engine import Action, resolve, settle_month, legal_actions
from mental_rental.model import setup
from mental_rental.bargaining import sale
from mental_rental.negotiation import propose, commit, respond, Term
from mental_rental.simulation import simulate, replay, resume


@pytest.mark.parametrize("phase", ["action", "spent", "rent"])
def test_two_off_turn_housemates_can_trade_and_counter(phase):
    r = combos()
    s = setup(r, 24)
    p, q, b, _ = s.order
    if phase == "spent":
        s = resolve(r, s, p, Action("Work"))
    if phase == "rent":
        s.seat = 4
        s.actions = dict.fromkeys(s.order, 0)
    initial = deepcopy(s)
    k = s.players[q].hand[0]
    opened = propose(r, s, q, sale(q, b, k, 3))
    first = opened.talk["pending"]["digest"]
    assert not legal_actions(r, opened, p)
    with pytest.raises(ValueError):
        commit(r, opened, first)
    with pytest.raises(ValueError):
        respond(opened, p, first, "close")
    if phase == "rent":
        with pytest.raises(ValueError):
            settle_month(r, opened, {})
    revised = propose(r, opened, b, sale(q, b, k, 2), first)
    assert revised.talk["pending"]["initiator"] == q
    sig = revised.talk["pending"]["digest"]
    end = commit(r, respond(revised, q, sig, "accept"), sig)
    assert s == initial and end.players[p] == s.players[p]
    assert end.actions == s.actions and end.used == s.used and end.active == s.active
    assert k in end.players[b].hand and k not in end.players[q].hand
    assert end.players[q].cash == 8 and end.players[b].cash == 4
    assert end.talk == {}


def test_open_table_does_not_leak_hands_or_bypass_rent_or_lease_end():
    r = combos()
    s = setup(r, 25)
    p, q, b, _ = s.order
    k = s.players[q].hand[0]
    with pytest.raises(ValueError):
        propose(r, s, b, sale(q, b, k, 1))
    with pytest.raises(ValueError):
        propose(r, s, q, (Term("rent", q, q, 0), Term("rent", b, b, 12)))
    with pytest.raises(ValueError):
        propose(combos(open_trading=False), s, q, sale(q, b, k, 1))
    with pytest.raises(ValueError):
        propose(r, replace(s, status="survived"), q, sale(q, b, k, 1))


def test_rent_phase_trades_replay_with_same_outcome(tmp_path):
    r = combos()
    r.config["victory_target"] = 20
    path = tmp_path / "game.jsonl"
    g = simulate(204, r, ledger=path)
    assert any(x["phase"] == "rent" for x in g.negotiations)
    assert any(
        x["active"] and x["active"] not in x["offer"]["participants"]
        for x in g.negotiations
    )
    h = replay(path, r)
    assert h.states[-1] == g.final
    seq = next(
        e["sequence"]
        for e in h.events
        if e["type"] == "OFFER_CREATED" and not e["active_player"]
    )
    replayed = resume(r, path, h.snapshot(seq), tmp_path / "resume.jsonl")
    assert replayed.states[-1] == g.final
