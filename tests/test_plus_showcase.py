"""Only the public position before week eight is part of the three-week preset."""

import pytest

from mental_rental.plus import DECK, EDITIONS, party_rewards, stage
from mental_rental import plus_seat


def test_three_weeks_has_exact_public_opening_and_independent_restart():
    g = plus_seat.three_weeks()
    assert (g.edition, g.seed, g.week, g.opener) == ("porch-10", 254101, 8, 1)
    assert g.vp == {1: 14, 2: 15, 3: 13, 4: 14}
    assert g.cash == {1: 6, 2: 6, 3: 3, 4: 0}
    assert len(g.history) == 35 and g.history[-1]["paid"][1] == 11
    assert not any((g.strikes, g.promises, g.offers, g.visits, g.bids))
    assert g.due(1) == "visit" and g.due(2) == "-"
    rows = list(g.beds.values()) + list(g.piles.values())
    assert sorted(card for row in rows for card in row) == sorted(DECK)
    assert [row[0] for row in g.piles.values()] == ["F19#1", "F12#2", "F24#2", "F17#1"]
    other = stage(g, 1, "G0:0")
    assert other.due(2) == "visit"
    assert plus_seat.three_weeks() == g


def test_three_weeks_requires_every_earlier_visit_and_ignores_later_play(
    tmp_path, monkeypatch
):
    expected = plus_seat.three_weeks()
    log = plus_seat.ROOT / "floor/1.jsonl"
    prefix = log.read_text().splitlines()
    monkeypatch.setattr(plus_seat, "ROOT", tmp_path)
    (tmp_path / "floor").mkdir()
    path = tmp_path / "floor/1.jsonl"
    path.write_text(prefix[0])
    with pytest.raises(ValueError, match="week eight"):
        plus_seat.three_weeks()
    marker = next(
        i for i, line in enumerate(prefix) if "Studio double. Frankie" in line
    )
    path.write_text("\n".join(prefix[:marker]) + "\ninvalid")
    assert plus_seat.three_weeks() == expected


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_ending_pairs_match_at_week_eight(n):
    a, b = (plus_seat.initial("finale", i) for i in (n, n + 4))
    assert a.week == b.week == 8
    assert a.rules._replace(hospitality=True) == b.rules
    b.edition = a.edition
    assert a == b


def test_bad_ending_and_out_of_range_fail():
    with pytest.raises(ValueError):
        plus_seat.week_eight("lastcall", 1)
    with pytest.raises(ValueError):
        plus_seat.initial("finale", 9)


def test_hospitality_pays_the_other_bedroom_for_stars_and_cash():
    one = ["F14#1", "F11#2", "F19#1"]
    two = ["F17#1", "F03#2", "F02#1"]
    old, new = EDITIONS["porch-10"], EDITIONS["porch-15"]
    assert party_rewards(old, "L", one, two) == (2, 0)
    assert party_rewards(new, "L", one, two) == (0, 4)
    assert party_rewards(new, "L", two, one) == (2, 0)
    assert party_rewards(new, "G", one, two) == (0, 0)


@pytest.mark.parametrize(
    "i, stars, wallets",
    [
        (1, (16, 18), (18, 6)),
        (5, (17, 17), (14, 10)),
    ],
)
def test_studio_host_hands_over_cash_moon_for_guest_star(i, stars, wallets):
    g = plus_seat.initial("finale", i)
    host = stage(g, 1, "S1:8")
    assert host.vp[1] == 16 and host.cash[1] == 14
    both = stage(host, 2, "S0:8")
    assert (both.vp[1], both.vp[2]) == stars
    assert (both.cash[1], both.cash[2]) == wallets
    assert both.beds == host.beds
