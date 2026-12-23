"""Play examples for the Plus One experiment."""

import pytest

from mental_rental.plus import DECK, start, stage
from mental_rental.plus_seat import view


def table():
    return start(253100, "porch-1", 1)


def test_all_pieces():
    a = table()
    assert a == table()
    assert len(DECK) == 48
    assert set(sum([*a.piles.values(), *a.beds.values()], [])) == set(DECK)
    with pytest.raises(ValueError):
        start(2, "bad", 1)


def test_card_day_and_party():
    a = table()
    b = stage(a, 1, "L0/-2@2x12:6 Two bucks")
    assert a.cash[1] == 6 and b.vp[1] == 2 and b.cash[1] == 14
    c = stage(b, 2, "L0:5 OK")
    assert c.beds[2][1] == a.beds[1][0]
    assert c.vp[1] == 2 and c.vp[2] == 1
    assert (c.cash[1], c.cash[2]) == (12, 16)
    with pytest.raises(ValueError, match="Full"):
        stage(c, 3, "L2:0")


@pytest.mark.parametrize(
    "bad", ["K4:4", "K0/0@1:4", "K0/-15:6", "L1/0x12:6", "S0", "S0:4.5"]
)
def test_refuse_bad_offer(bad):
    a = table()
    with pytest.raises(ValueError):
        stage(a, 1, bad)
    assert a == table()


def test_reserved_and_before_work():
    a = stage(table(), 1, "K0/0@3:5")
    with pytest.raises(ValueError, match="reserved"):
        stage(a, 2, "K0:8")
    with pytest.raises(ValueError, match="price"):
        stage(stage(table(), 1, "K0/7:5"), 2, "K0:8")
    b = stage(a, 2, "L1:6")
    assert b.piles["L"][-1] == a.beds[2][0] and b.beds[2][0] == a.piles["L"][0]
    c = stage(b, 3, "K0:4")
    assert c.visits["K"] == [1, 3]
    with pytest.raises(ValueError):
        stage(b, 3, "K0/3:4")


def inspection(a):
    for p, r in zip(a.order, "KLGS"):
        a = stage(a, p, r + "0:6")
    return a


def pay(a, bids):
    for p, n in enumerate(bids, 1):
        a = stage(a, p, str(n))
    return a


def test_secret_bids_count_and_pass():
    a = inspection(table())
    b = stage(a, 1, "12")
    assert view(b, 3) == view(a, 3) and a.bids == {}
    for p, x in ((1, "6"), (2, "-1"), (2, "15"), (5, "5")):
        with pytest.raises(ValueError):
            stage(b, p, x)
    c = pay(a, [10, 6, 6, 10])
    assert c.opener == 4 and c.cash[4] == 4 and c.cash[1] == 4
    assert not c.promises and not c.bids and c.week == 2


@pytest.mark.parametrize("week,strikes,result", [(3, 2, 0), (10, 0, 0), (2, 1, 1)])
def test_finish(week, strikes, result):
    a = inspection(table())
    a.week, a.strikes, a.vp[1] = week, strikes, 20
    b = pay(a, [0] * 4)
    assert b.result == result and b.due(1) == "end"
    with pytest.raises(ValueError):
        stage(b, 1, "K1:5")


def test_moving_job_and_finish_requires_paid_rent():
    a = start(253100, "porch-2", 1)
    assert stage(a, 1, "K0:0").cash[1] == 6
    b = stage(a, 1, "K2:8")
    assert b.cash[1] == 14 and b.beds[1][1] == a.piles["K"][0]
    c = inspection(a)
    c.vp[4] = 21
    assert pay(c, [5, 6, 6, 6]).result is None
    assert pay(c, [6] * 4).result == 4
    c.week = 10
    assert pay(c, [6, 6, 6, 5]).result == 0


def test_declined_invitation_frees_chair():
    a = start(253100, "porch-2", 1)
    b = stage(a, 1, "K3/2@2x12:8")
    with pytest.raises(ValueError, match="still to act"):
        stage(b, 2, "L2/0@1:4")
    c = stage(b, 2, "L2:4")
    assert c.offers["K"].only == 0 and c.offers["K"].price == 0
    d = stage(c, 3, "K0:4")
    assert d.beds[1] == b.beds[1] and d.visits["K"] == [1, 3]
    assert stage(b, 2, "K0:0").beds[1][0] == b.beds[2][1]


def test_only_tied_scores_consider_rent_first():
    a = inspection(start(253100, "porch-2", 1))
    a.vp[1] = a.vp[2] = 20
    a.cash[1], a.cash[2] = 11, 9
    assert pay(a, [5, 8, 6, 6]).result == 1
    a.edition = "porch-3"
    assert pay(a, [5, 8, 6, 6]).result == 2
    assert pay(a, [6, 6, 6, 6]).result == 1
    a.cash[1] = 9
    assert pay(a, [6, 6, 6, 6]).result == 2
    a.vp[1] = 21
    assert pay(a, [5, 8, 6, 6]).result == 1


def test_first_finish_shortfall_is_final_only_in_fourth_print():
    b = inspection(start(253100, "porch-4", 1))
    assert pay(b, [5, 6, 6, 6]).result is None
    b.vp[2] = 20
    assert pay(b, [5, 6, 6, 6]).result == 0
    b.vp[3] = 20
    b.cash[3] = 9
    b.cash[2] = 15
    assert pay(b, [5, 6, 7, 6]).result == 3
    b.edition = "porch-3"
    assert pay(b, [5, 6, 6, 6]).result is None


def test_one_job_includes_personal_trade():
    a = start(253100, "porch-5", 1)
    host = stage(a, 1, "L2/2@2x21:6")
    guest = stage(host, 2, "L0:8")
    assert guest.cash[2] == 12 and guest.cash[1] == 16
    assert guest.beds[2][0] == host.beds[1][1]
    assert guest.piles == host.piles
    with pytest.raises(ValueError, match="Swap is your job"):
        stage(host, 2, "L2:6")
    assert stage(stage(a, 1, "L0/1:2"), 2, "L1:5").cash[2] == 13


def test_submitter_can_keep_or_flip_even_if_all_previous_hosts_locked():
    a = start(2, "porch-5", 1)
    for p, r in enumerate("KLG", 1):
        a = stage(a, p, r + "0/99:4")
    for p in (1, 2, 3):
        with pytest.raises(ValueError):
            stage(a, 4, "KLG"[p - 1] + "0:2")
    for j in range(4):
        b = stage(a, 4, f"S{j}:5")
        assert b.due(1) == "bid"
        assert sorted(sum([*b.piles.values(), *b.beds.values()], [])) == sorted(DECK)
        assert b.cash[4] == (14 if j else 6)


def test_matching_moons_trigger_on_exchange():
    a = start(253200, "porch-5", 1)
    b = stage(a, 1, "L2/-2@2x32:6")
    g = stage(b, 2, "L0:7")
    assert g.cash[1] == 12
    assert g.cash[2] == 6 + 2 + 8 + 4
    assert g.vp[1] == 2 == b.vp[1]
    assert g.beds[2][1] == a.beds[1][2]
    assert b.beds[2] == a.beds[2] and b.piles == g.piles
