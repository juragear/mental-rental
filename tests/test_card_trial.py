"""Deck composition and effects in the keyless furnishing experiment."""

from collections import Counter
from copy import deepcopy

import pytest

from mental_rental.card_trial import card_trial, omitted
from mental_rental.engine import check
from mental_rental.finished_rooms import Design, board, prepare, deal, use, use_turn
from mental_rental.room_run import simulate
from mental_rental.table import flatmates, house


def trial(variant="theme"):
    d = Design(target=13, private=2, private_step=1, base=20, increase=3)
    r = prepare(card_trial(flatmates(), variant), d)
    return r, d, deal(r, 130)[0]


def order(s):
    front = [s.players[p].hand[i] for i in range(3) for p in s.order]
    return front + s.decks["furnishings"]


def place(s, key, p, room):
    hands = [v.hand for v in s.players.values()]
    next(h for h in hands + [s.decks["furnishings"]] if key in h).remove(key)
    s.installed[key] = (p, room)


@pytest.mark.parametrize(
    "variant, count",
    [("base", 70), ("theme", 70), ("thin", 60), ("luxury", 65), ("rare", 60)],
)
def test_shuffled_deck(variant, count):
    _, _, control = trial("base")
    r, _, s = trial(variant)
    assert len(order(s)) == count
    assert s.order == control.order and s.layout == control.layout
    assert order(s) == [k for k in order(control) if k not in omitted(r)]
    assert all(s.players[p].hand[3:] == control.players[p].hand[3:] for p in s.order)
    if count < 70:
        assert {r.cards[k].price for k in omitted(r)} == (
            {5} if count == 65 else {4, 5}
        )
        assert all(
            k.endswith("#2") and r.cards[k].category == "Décor" for k in omitted(r)
        )
    check(r, s)


def test_version_and_inputs():
    r = flatmates()
    assert card_trial(r, "theme").scenario["card_trial"]["version"] == "furnishings-v1"
    assert "card_trial" not in r.scenario
    with pytest.raises(ValueError):
        card_trial(r, "unsupported")
    with pytest.raises(ValueError):
        card_trial(house(), "theme")


def test_breakfast_and_coffee():
    from mental_rental.finished_rooms import value

    r, d, s = trial()
    p, q = s.order[:2]
    place(s, "F14#1", p, "R05")
    assert board(r, s, d).points[p] == 0
    place(s, "F17#1", q, "R05")
    assert board(r, s, d).points[p] == 4
    with pytest.raises(ValueError):
        value(r, s, d, board(r, s, d), "F17#1")
    spent, used = Counter(), set()
    with pytest.raises(ValueError):
        use(r, s, d, p, "F14#1", 0, spent, used)
    assert not spent and not used
    t = use_turn(r, s, d, "F17#1", 1, spent, used)
    assert t.players[p].cash == 11 and t.players[q].cash == 9
    assert spent[p] == 0 and t.actions[p] == 1 and t.active == q
    with pytest.raises(ValueError):
        use(r, t, d, p, "F17#1", 0, spent, used)
    del t.installed["F17#1"]
    assert board(r, t, d).points[p] == 0


@pytest.mark.parametrize("left", [0, 1, 2])
def test_projector_guest_draws_first(left):
    r, d, s = trial()
    p, q = s.order[:2]
    place(s, "F27#1", q, "R06")
    place(s, "F21#1", p, "R06")
    deck = s.decks["furnishings"]
    s.discards["furnishings"].extend(deck[left:])
    del deck[left:]
    initial = deepcopy(s)
    receipt = {}
    used, spent = set(), Counter()
    with pytest.raises(ValueError):
        use(r, s, d, p, "F27#1", None, spent, used, receipt)
    assert not used and not spent and not receipt
    t = use(r, s, d, p, "F27#1", 1, spent, used, receipt)
    assert s == initial and not t.decks["furnishings"]
    assert receipt["drawn"] == deck[:1] and receipt["host_drawn"] == deck[1:]
    assert t.players[p].hand == s.players[p].hand + deck[:1]
    assert t.players[q].hand == s.players[q].hand + deck[1:]
    assert t.players[p].cash == 8 and t.players[q].cash == 9 and spent[p] == 1
    check(r, t)


def test_trace_repeatable():
    r, d, _ = trial("luxury")
    trace = []
    res = simulate(r, 610106, d, {"P3": "hold"}, trace)
    assert trace[0]["trial"] == r.scenario["card_trial"]
    assert res == simulate(r, 610106, d, {"P3": "hold"})
    assert (
        res["Play"] + res["Work"] + res.get("Use", 0) + res["Draw"] == res["months"] * 8
    )
    assert not res.get("soldP3") and len(trace) == res["months"] + 1
