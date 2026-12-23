"""Last Call removes the free walk-in after declining and the last round of writing."""

import json
import pytest
from mental_rental.plus import checkout, stage, start
from mental_rental import plus_seat


@pytest.mark.parametrize("price", [-3, 0, 3])
@pytest.mark.parametrize("counter", [False, True])
def test_standing_price_drops_the_swap_and_invitation_only(price, counter):
    g = start(72, "porch-14", 1)
    h = stage(g, 1, f"K0/{price}@3x12:8")
    if counter:
        h = stage(h, 3, "?1x23")
    released = stage(h, 1 if counter else 3, "pass")
    assert released.due(2) == "visit"
    assert released.offers["K"].price == price
    guest = stage(released, 2, "K0:8")
    assert guest.beds == g.beds and not guest.history[-1]["trade"]
    assert guest.history[-1]["price"] == price
    assert h.offers["K"].only == 3 and h.offers["K"].give == 1


def test_too_expensive_after_pass_and_no_change_to_duet():
    for edition in ["porch-14", "porch-9"]:
        h = stage(start(72, edition, 1), 1, "G0/7@2:8")
        h = stage(h, 2, "pass")
        if edition == "porch-9":
            assert stage(h, 2, "G0:8").history[-1]["price"] == 0
        else:
            with pytest.raises(ValueError, match="Cannot settle"):
                stage(h, 2, "G0:8")
            assert stage(h, 2, "L0:8").due(3) == "visit"


@pytest.mark.parametrize(
    "week,high,cash,winner",
    [
        (10, 16, (10, 12, 6, 4), 2),
        (6, 20, (10, 9, 8, 5), 1),
        (6, 20, (8, 8, 8, 8), 2),
        (10, 16, (9, 8, 7, 7), 0),
    ],
)
def test_last_wallets_and_ties(week, high, cash, winner):
    g = start(0, "porch-14", 1)
    g.week = week
    g.vp.update({1: high, 2: high})
    g.cash = dict(enumerate(cash, 1))
    g.promises = dict.fromkeys(g.cash, 8)
    with pytest.raises(ValueError, match="every wallet"):
        stage(g, 1, "0")
    h = g
    for p, m in checkout(g):
        h = stage(h, p, m)
    assert h.result == winner and not any(h.cash.values())
    assert checkout(h) == [] and g.result is None and not g.bids


@pytest.mark.parametrize("week", [9, 10])
def test_console_closes_only_a_final_bill(week, tmp_path, monkeypatch):
    monkeypatch.setattr(plus_seat, "ROOT", tmp_path)
    (tmp_path / "lastcall").mkdir()
    g = start(5, "porch-14", 1)
    g.week = week
    for p, r in enumerate("KLG", 1):
        g = stage(g, p, r + "0:8")
    assert not checkout(g)
    games = {1: g}
    plus_seat.do_lines("lastcall", 4, games, ["1 S0:8"])
    commands = [
        json.loads(line)
        for line in (tmp_path / "lastcall/1.jsonl").read_text().splitlines()
    ]
    if week == 9:
        assert games[1].due(1) == "bid"
        assert stage(games[1], 1, "0").bids == {1: 0}
        assert commands == [[4, "S0:8"]]
    else:
        assert games[1].result == 0 and len(commands) == 5
        assert commands[1:] == [[p, "6"] for p in range(1, 5)]
