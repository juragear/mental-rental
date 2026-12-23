"""Only the payout for moving a card changes in the paired trial."""

from dataclasses import replace
import pytest

from mental_rental.house_rules import PLAYERS, RULES, initial, stage
from mental_rental.wage_seat import TABLES, cli, read, review, view
from mental_rental.plus import DECK


def test_schedule_and_unchanged_setup():
    assert len(TABLES) == 60
    assert set(TABLES.values()) == {(n, w) for n in range(1, 31) for w in (5, 6)}
    assert sum(w == 5 for n, w in list(TABLES.values())[:30]) == 15
    for n, w in TABLES.values():
        base = initial(n)
        g = initial(n, wage=w)
        assert g.rules.edition == f"house-rules-1-wage-{w}"
        assert replace(g, rules=RULES) == base
        assert replace(g.rules, edition=RULES.edition, wage=8) == RULES


@pytest.mark.parametrize("wage", (5, 6, 8))
def test_work_optional_after_scoring(wage):
    g = initial(4, wage=wage)
    for p in PLAYERS:
        g = stage(g, p, "p8")
    prior = view(g, 2)
    g = stage(g, 1, "8")
    assert view(g, 2) == prior
    for p in (2, 3, 4):
        g = stage(g, p, "8")
    room = DECK[g.beds[1][0]].day
    work = stage(g, 1, room + "1")
    keep = stage(g, 1, room + "0")
    assert work.vp == keep.vp and work.vp[1] >= 1
    assert work.cash[1] == 6 + wage and keep.cash[1] == 6
    assert work.beds[1][0] == g.piles[room][0]
    assert keep.beds == g.beds and keep.piles == g.piles
    assert f"W{wage} " in view(work, 2)


@pytest.mark.parametrize("wage", (-1, 0, 4, 5.0, 7, 9, True, "6"))
def test_unsupported_experiment(wage):
    with pytest.raises(ValueError):
        initial(1, wage=wage)


def test_cli_roundtrip_and_hidden_payments(tmp_path, capsys):
    for p in PLAYERS:
        cli(str(p), "", ["1 p8", "2 p8"], tmp_path)
    g = read(1, tmp_path)
    with pytest.raises(ValueError):
        review(g, 3)
    capsys.readouterr()
    cli("1", "", ["1 13", "2 16"], tmp_path)
    assert "Rejected 2" in capsys.readouterr().out
    cli("2", "look", ["1"], tmp_path)
    assert capsys.readouterr().out.strip() == "1 " + view(g, 2).strip()
    assert read(1, tmp_path).sealed == {1: 13}
    assert not read(2, tmp_path).sealed
