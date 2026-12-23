"""The fourth tabletop experiment uses the v3 opening and physical pieces."""

import sys
import pytest

from mental_rental.__main__ import arguments, main, select_rules
from mental_rental.engine import Action, check, legal_actions, resolve
from mental_rental.model import SCENARIO, read, setup
from mental_rental.table import flatmates, furnish, house


def test_versioned_experiment_keeps_v3_opening_and_selects_new_costs():
    base = house()
    r = flatmates()
    before, s = setup(base, 3), setup(r, 3)
    assert base == house() and r == flatmates()
    assert s.game_id != before.game_id and r.cards.keys() == base.cards.keys()
    assert (s.decks, s.layout, s.order) == (before.decks, before.layout, before.order)
    assert s.players == before.players
    assert r.scenario["secret"]["cap"] == 32
    assert base.scenario["secret"]["cap"] == 1
    assert r.scenario["jobs"]["max_fee"] == 16
    assert {k[:3] for k, c in r.cards.items() if c != base.cards[k]} == {"O18", "O36"}


@pytest.mark.parametrize("flag", ["ask_first", "open_rescue", "room_income"])
def test_flatmates_switches_require_booleans(flag):
    with pytest.raises(ValueError, match="Invalid table switch"):
        furnish({**read(SCENARIO.with_name("house.json")), flag: 1})


@pytest.mark.parametrize("code,amount", [("O18", 5), ("O36", 10)])
@pytest.mark.parametrize("host_paid", [False, True])
def test_every_shared_event_pays_ten_per_action_in_total(code, amount, host_paid):
    r = flatmates()
    s = setup(r, 1)
    p, q, other, _ = s.order
    k = code + "#1"
    second = ("F42#1", q, "R07") if code == "O18" else ("F11#1", p, "R05")
    for card, who, room in [(k, p, None), ("F41#1", p, "R07"), second]:
        zones = [*s.decks.values(), *(v.hand for v in s.players.values())]
        next(z for z in zones if card in z).remove(card)
        if room:
            s.installed[card] = who, room
        else:
            s.players[who].hand.append(card)
    targets = (p, q) if host_paid else (q, other)
    helpers = (q,) if code == "O36" else ()
    a = Action("Event", k, targets=targets, approvals=helpers)
    assert a in legal_actions(r, s, p)
    if helpers:
        with pytest.raises(ValueError):
            resolve(r, s, p, a)
    after = resolve(r, s, p, a, helpers)
    check(r, after)
    for player in s.order:
        assert after.players[player].cash == s.players[player].cash + amount * (
            player in targets
        )
        assert s.actions[player] - after.actions[player] == int(player in (p, *helpers))
    assert 2 * amount == 10 * (1 + len(helpers))


def test_flatmates_cli_ledger_round_trip(tmp_path, monkeypatch, capsys):
    parser = arguments()
    assert select_rules(parser, parser.parse_args(["--v4"])) == flatmates()
    for flag in ("--house", "--table", "--balanced", "--planner"):
        with pytest.raises(SystemExit):
            select_rules(parser, parser.parse_args(["--v4", flag]))
    path = str(tmp_path / "flatmates.jsonl")
    name = ["mental_rental", "--v4"]
    monkeypatch.setattr(sys, "argv", [*name, "--seed", "3", "--ledger", path])
    main()
    result = capsys.readouterr().out
    assert "house-table-v4" in result
    monkeypatch.setattr(sys, "argv", [*name, "--replay", path])
    main()
    line = capsys.readouterr().out.splitlines()[0]
    assert "events verified" in line and line.split()[-1] in result
