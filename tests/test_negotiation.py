from dataclasses import replace
import pytest
from mental_rental.bargaining import sale, observe, negotiate
from mental_rental.model import load_rules, SCENARIO, setup
from mental_rental.engine import Action, legal_actions, resolve
from mental_rental.negotiation import Term, propose, respond, next_party, commit
from mental_rental.simulation import simulate, resume, replay


@pytest.fixture
def r():
    return load_rules(scenario=SCENARIO.with_name("phase3.json"))


@pytest.fixture
def s(r):
    return setup(r, 42)


def sign(s):
    sig = s.talk["pending"]["digest"]
    while p := next_party(s):
        s = respond(s, p, sig, "accept")
    return s, sig


def finish(r, s):
    return commit(r, *sign(s))


def test_offer_open(r, s):
    terms = sale("P2", "P3", "F33#1", 2)
    for p, bundle in [
        ("P1", terms),
        ("P2", sale("P3", "P2", "F04#1", 2)),
        ("P2", (Term("vp", "P2", "P3", 1),)),
    ]:
        with pytest.raises(ValueError):
            propose(r, s, p, bundle)
    for start in (s, resolve(r, s, "P2", Action("Work"))):
        opened = propose(r, start, "P2", terms)
        assert opened.players == start.players and not legal_actions(r, opened, "P2")
        for how in ("close", "withdraw"):
            assert (
                respond(opened, "P2", opened.talk["pending"]["digest"], how).players
                == start.players
            )
    s.seat = 4
    with pytest.raises(ValueError):
        propose(r, s, "P2", terms)


def test_offer_consent(r, s):
    old = propose(r, s, "P2", sale("P2", "P3", "F33#1", 2))
    first = old.talk["pending"]["digest"]
    new = propose(r, old, "P3", sale("P2", "P3", "F33#1", 1), first)
    assert new.talk["signed"] == ["P3"]
    sig = new.talk["pending"]["digest"]
    with pytest.raises(ValueError):
        respond(new, "P2", first, "accept")
    with pytest.raises(ValueError):
        commit(r, new, sig)
    assert respond(new, "P2", sig, "reject").players == s.players
    assert finish(r, new).players["P2"].cash == 7
    assert observe(r, s, "P2") == observe(r, old, "P2")
    s.players["P3"].hand.clear()
    assert observe(r, s, "P2") == observe(r, old, "P2")


def test_cash_card_trade(r, s):
    sale_terms = sale("P2", "P3", "F33#1", 2)
    terms = (*sale_terms, Term("cash", "P4", "P3", 1))
    ready, sig = sign(propose(r, s, "P2", terms))
    result = commit(r, ready, sig)
    assert [result.players[p].cash for p in s.order] == [8, 5, 5, 6]
    assert "F33#1" in result.players["P3"].hand and not result.used
    with pytest.raises(ValueError):
        commit(r, result, sig)
    ready.players["P4"].cash = 0
    with pytest.raises(ValueError):
        commit(r, ready, sig)
    assert ready.players["P2"].cash == 6
    for invalid in [
        (*sale_terms, sale_terms[0]),
        (Term("cash", "P2", "P3", 1), Term("cash", "P3", "P2", 1)),
    ]:
        with pytest.raises(ValueError):
            propose(r, s, "P2", invalid)
    offered = propose(r, s, "P2", sale_terms[:1])
    swap = propose(
        r,
        offered,
        "P3",
        (sale_terms[0], Term("hand", "P3", "P2", "O21#1")),
        offered.talk["pending"]["digest"],
    )
    assert "O21#1" in finish(r, swap).players["P2"].hand


def test_housing_bundle(r, s):
    room = Term("room", "P2", "P2", "R01")
    moved = finish(r, propose(r, s, "P2", (room,)))
    assert moved.players["P2"].rent == 6
    changed = finish(
        r,
        propose(
            r,
            s,
            "P2",
            (room, Term("rent", "P2", "P2", 0), Term("rent", "P4", "P4", 14)),
        ),
    )
    assert changed.players["P2"].rent == 0
    with pytest.raises(ValueError):
        propose(r, s, "P2", (Term("room", "P2", "P2", "R02"),))
    with pytest.raises(ValueError):
        propose(r, s, "P2", (room, Term("rent", "P2", "P2", 0)))


def test_installed_trade(r, s):
    r = replace(r, config=dict(r.config, ownership_tokens_per_player=1))
    for p, k in [("P2", "F08#1"), ("P3", "F04#1")]:
        s.players[p].hand.remove(k)
        s.installed[k] = (p, s.players[p].room)
    terms = (
        Term("installed", "P2", "P3", "F08#1"),
        Term("installed", "P3", "P2", "F04#1"),
    )
    with pytest.raises(ValueError):
        propose(r, s, "P2", terms[:1])
    result = finish(r, propose(r, s, "P2", terms))
    assert result.installed["F08#1"] == ("P3", "R03")
    assert result.players == s.players


def test_turn_permission(r, s):
    k = "F17#1"
    s.players["P1"].hand.remove(k)
    s.installed[k] = ("P1", "R05")
    terms = (Term("access", "P1", "P2", k), Term("cash", "P2", "P1", 1))
    granted = finish(r, propose(r, s, "P2", terms))
    assert granted.players["P2"].cash == 5
    work = Action("Work", k)
    worked = resolve(r, granted, "P2", work)
    assert worked.players["P2"].cash == 13 and work not in legal_actions(
        r, worked, "P2"
    )
    assert not resolve(r, worked, "P2", Action("End")).permissions


@pytest.mark.parametrize("limit", ["attempts", "participants", "terms", "candidates"])
def test_negotiation_limits(r, s, limit):
    r.scenario["negotiation"][limit] = 0
    assert negotiate(r, s, [], None) == s


def test_negotiation_limits_replay(tmp_path, r):
    path = tmp_path / "game.jsonl"
    run = simulate(42, r, ledger=path)
    history = replay(path, r)
    assert run.final == history.states[-1] and run.final.month == 12
    assert len(run.turns) == 96
    counter = next(e for e in history.events if e["type"] == "COUNTEROFFER_CREATED")
    dest = tmp_path / "resume.jsonl"
    resume(r, path, history.snapshot(counter["sequence"]), dest)
    assert path.read_bytes() == dest.read_bytes()
    assert any(t["type"] == "OFFER_REJECTED" for t in run.negotiations)
    assert any(
        t["type"] == "TRADE_COMMITTED" and t["offer"]["revision"] > 1
        for t in run.negotiations
    )
