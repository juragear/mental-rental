from itertools import product

import pytest

from mental_rental.room_rent import resolve, settle


ORDER = ["P1", "P2", "P3", "P4"]


def test_independent_secret_commitments_and_cover():
    cash = dict.fromkeys(ORDER, 9)
    honest = settle(ORDER, cash, 24, 0, 1, {}, [], {})
    cheat = settle(ORDER, cash, 24, 0, 1, {}, [], {"P2": "freeride"})
    assert honest.promises == cheat.promises == dict.fromkeys(ORDER, 6)
    assert cheat.bids == {**honest.bids, "P2": 0}
    assert cheat.short == 6
    insurance = settle(ORDER, cash, 24, 1, 2, {}, [cheat], {"P2": "freeride"})
    assert insurance.bids == {"P1": 9, "P2": 0, "P3": 9, "P4": 9}
    assert insurance.paid["P4"] == 6 and insurance.short == 0
    assert cash == dict.fromkeys(ORDER, 9)
    assert settle(ORDER, cash, 24, 1, 5, {}, [cheat] + [honest] * 3, {}).bids["P1"] == 6
    assert settle(ORDER, cash, 24, 2, 5, {}, [cheat] + [honest] * 3, {}).bids["P1"] == 9


def test_public_split_and_voluntary_deviations():
    cash = dict(zip(ORDER, [3, 12, 6, 14], strict=True))
    styles = {"P3": "opportunist", "P4": "controller"}
    bill = settle(ORDER, cash, 24, 0, 1, styles, [], {})
    assert bill.promises == dict(zip(ORDER, [3, 6, 6, 9], strict=True))
    assert bill.bids == dict(zip(ORDER, [3, 6, 4, 8], strict=True))
    fixed = settle(ORDER, cash, 24, 0, 1, styles, [], {"P3": "honest", "P4": "shave"})
    assert fixed.short == 1 and fixed.bids["P3"] == 6
    no_cash = settle(ORDER, cash, 36, 0, 1, {}, [], {})
    assert no_cash.short == 36 and sum(no_cash.paid.values()) == 0


def test_every_bid_combination_for_small_wallets():
    cash = dict.fromkeys(ORDER, 3)
    for bids in product(range(4), repeat=4):
        bill = resolve(ORDER, cash, 6, cash, dict(zip(ORDER, bids, strict=True)))
        assert bill.short == max(0, 6 - sum(bids))
        assert bill.short + sum(bill.paid.values()) == 6
        assert all(0 <= bill.paid[p] <= bill.bids[p] <= cash[p] for p in ORDER)


@pytest.mark.parametrize("invalid", [-1, 7, 0.5, True])
def test_invalid_reveal_fails_atomically(invalid):
    cash = dict.fromkeys(ORDER, 6)
    with pytest.raises(ValueError):
        resolve(ORDER, cash, 24, cash, {**cash, "P4": invalid})
    assert cash == dict.fromkeys(ORDER, 6)
    with pytest.raises(ValueError):
        resolve(ORDER[:3], cash, 24, cash, cash)


def test_catch_up_is_voluntary():
    cash = dict.fromkeys(ORDER, 15)
    initial = settle(ORDER, cash, 20, 0, 1, {}, [], {"P1": "combo"})
    assert initial.bids["P1"] == 0 and initial.short == 5
    refusal = settle(
        ORDER, cash, 20, 1, 2, {}, [initial], {"P1": "refuse"}, catch_up=True
    )
    assert refusal.promises["P1"] > 5 and refusal.bids["P1"] == 0
    assert sum(refusal.promises.values()) == 20
