from collections import Counter
import pytest
from mental_rental.access import Access, access_visit, activate, beneficiary, quote
from mental_rental.model import setup
from mental_rental.table import house


def kitchen():
    r = house()
    s = setup(r, 42)
    for name, p in (("Breakfast bar", "P1"), ("Coffee maker", "P2")):
        k = next(i for i, c in r.cards.items() if c.name == name)
        s.installed[k] = (p, "R05")
    return r, s, k


def test_owner_fee_and_third_party():
    r, s, k = kitchen()
    used = set()
    assert activate(r, s, "P3", k, used, 4, 2, True) == "P1"
    assert [s.players[p].cash for p in ["P1", "P2", "P3"]] == [9, 10, 10]
    for fee in [None, -1, 50, 0]:
        with pytest.raises(ValueError):
            activate(r, s, "P3", k, used if fee == 0 else set(), 4, fee, True)


def test_controller_limits():
    r, s, k = kitchen()
    assert activate(r, s, "P1", k, set(), 4, 0, True) is None
    assert activate(r, s, "P2", k, set(), 4, 0, True) == "P1"
    del s.installed[k]
    assert beneficiary(r, s, "P2", "R05") is None
    s.installed = {
        i: (p, "R05")
        for p, i in zip(
            s.order,
            [i for i, c in r.cards.items() if "R05" in c.rooms and c.slots == 1][:3],
        )
    }
    assert beneficiary(r, s, "P4", "R05") is None


def test_owner_choice():
    r, s, k = kitchen()
    for tactic, expected in [
        ("deny", None),
        ("free", 0),
        ("normal", 1),
        ("premium", None),
    ]:
        assert quote(s, "P1", "P2", 4, 2, Access("mixed", "P2", tactic))[1] == expected
    stats = Counter()
    used = set()
    access_visit(r, s, "P1", used, 2, stats, Access("mixed", "P2", "normal"))
    assert used == {k} and stats["counter"] == 1 and stats["paid"] == 1
    with pytest.raises(ValueError):
        Access("oops", "P1", "normal")
