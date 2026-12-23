"""Examples for the physical-table edition and its independent CLI path."""

import sys
from collections import Counter
from copy import deepcopy

import pytest

from mental_rental.__main__ import arguments, main, select_rules
from mental_rental.balance import balanced
from mental_rental.bargaining import market_ask, observe, quote, search
from mental_rental.engine import Action, eligible, legal_actions, resolve
from mental_rental.model import setup
from mental_rental.table import table, trial
from mental_rental.territory import keys


def put(s, k, p, room=None):
    zone = next(
        z for z in [*s.decks.values(), *(v.hand for v in s.players.values())] if k in z
    )
    zone.remove(k)
    if room:
        s.installed[k] = p, room
    else:
        s.players[p].hand.append(k)


def test_table_deal_and_printed_prices_preserve_copies_and_legacy_edition():
    old = balanced()
    r = table()
    assert old == balanced() and old.cards.keys() == r.cards.keys()
    assert setup(r, 1).game_id != setup(old, 1).game_id
    for player in setup(r, 1).players.values():
        assert Counter(k[0] for k in player.hand) == {"F": 3, "O": 1}
    decor = {c.id for c in r.cards.values() if c.category == "Décor"}
    assert len(decor) == 25
    for code in decor | {"O18", "O36"}:
        assert r.cards[code + "#1"] == r.cards[code + "#2"]
    amenities = [c for c in r.cards.values() if c.category == "Amenity"]
    assert len(amenities) == len({c.id for c in amenities}) == 20
    assert {(c.price, c.vp) for c in amenities} == {(2, 2)}
    for k, price, points in [
        ("F01#1", 1, 1),
        ("F03#1", 4, 3),
        ("F44#2", 3, 3),
        ("F45#1", 5, 4),
    ]:
        assert (r.cards[k].price, r.cards[k].vp) == (price, points)


def test_furnishing_quote_uses_public_print_and_spare_cash_only():
    r = table()
    s = setup(r, 3)
    p, buyer, other, _ = s.order
    s.players[p].cash = 1
    s.players[buyer].cash = 14
    view = observe(r, s, p)
    k = "F03#2"
    assert k in view.hand
    assert quote(r, view, k, buyer, 14, 7) == 2
    assert market_ask(r, view, "O21#1", 5) == 5
    assert market_ask(balanced(), view, k, 4) == 4
    after = deepcopy(s)
    a, b = after.players[buyer], after.players[other]
    a.hand, b.hand = b.hand, a.hand
    for deck in after.decks.values():
        deck.reverse()
    same = observe(r, after, p)
    assert same == view
    listing = search(r, view, 24, [])
    assert listing and listing == search(r, same, 24, [])
    for cash, expected in [(8, 1), (7, 0)]:
        a.cash = cash
        assert quote(r, observe(r, after, p), k, buyer, cash, 7) == expected


@pytest.mark.parametrize("k,amount,helped", [("O18#1", 3, False), ("O36#2", 5, True)])
def test_two_selected_recipients_can_include_the_host(k, amount, helped):
    r = table()
    s = setup(r, 1)
    p, q = s.order[:2]
    put(s, k, p)
    put(s, "F41#1", p, "R07")
    assert not eligible(r, s, p, k)
    if k == "O18#1":
        put(s, "F42#1", q, "R07")
    else:
        put(s, "F11#1", p, "R05")
    assert eligible(r, s, p, k)
    consent = (q,) if helped else ()
    action = Action("Event", k, targets=(p, q), approvals=consent)
    assert action in legal_actions(r, s, p)
    assert Action("Event", k, targets=(p, p)) not in legal_actions(r, s, p)
    if helped:
        with pytest.raises(ValueError):
            resolve(r, s, p, action)
    result = resolve(r, s, p, action, consent)
    for seat in s.order:
        payout = amount if seat in (p, q) else 0
        assert result.players[seat].cash == s.players[seat].cash + payout
        assert result.actions[seat] == s.actions[seat] - int(
            seat == p or seat in consent
        )
    assert k in result.discards["opportunities"] and k not in result.players[p].hand


def test_vanity_restoration_scores_bathroom_decor_or_uses_garage():
    r = table()
    s = setup(r, 3)
    p, q = s.order[:2]
    k = "O08#1"
    put(s, k, p)
    put(s, "F44#1", p, "R07")
    a = Action("Event", k)
    assert eligible(r, s, p, k) and a not in legal_actions(r, s, p)
    put(s, "F36#1", q, "R09")
    contract = r.scenario["jobs"]["contracts"]["O08"]
    assert r.cards[k].name == contract["name"] == "Vanity restoration"
    key = next(key for key in keys(r, s, p, a) if key.room == "R09" and key.fee == 2)
    t = resolve(r, s, p, a, key=key, signature=q)
    assert t.players[p].cash == s.players[p].cash + 8
    assert t.players[q].cash == s.players[q].cash + 2
    assert t.actions == s.actions and t.spent_keys == ["R09"]


def test_two_sale_goals_share_the_same_nonstacking_discount():
    r = table()
    s = setup(r, 5)
    p = s.order[0]
    for k in ("O07#1", "O50#1"):
        put(s, k, p)
    from dataclasses import replace

    # Changing display copy must never turn the second sale into an extra discount.
    r.cards["O50#1"] = replace(r.cards["O50#1"], name="Shop sale")
    t = resolve(r, s, p, Action("Event", "O07#1"))
    assert Action("Event", "O50#1") not in legal_actions(r, t, p)
    assert r.cards["O07#1"].goal != r.cards["O50#1"].goal


def test_cli_table_ledger_replays_and_rejects_mixed_editions(
    tmp_path, monkeypatch, capsys
):
    parser = arguments()
    assert select_rules(parser, parser.parse_args(["--table"])) == table()
    for flag in ("--balanced", "--combos"):
        with pytest.raises(SystemExit):
            select_rules(parser, parser.parse_args(["--table", flag]))
    path = str(tmp_path / "table.jsonl")
    monkeypatch.setattr(
        sys, "argv", ["mental_rental", "--table", "--seed", "3", "--ledger", path]
    )
    main()
    result = capsys.readouterr().out
    assert "house-table-v2" in result
    monkeypatch.setattr(sys, "argv", ["mental_rental", "--table", "--replay", path])
    main()
    verified = capsys.readouterr().out.splitlines()[0]
    assert "events verified" in verified and verified.split()[-1] in result


def test_margin_for_a_counter_requires_a_profitable_fallback():
    parser = arguments()
    with pytest.raises(SystemExit):
        select_rules(parser, parser.parse_args(["--balanced", "--haggle"]))
    r = select_rules(parser, parser.parse_args(["--table", "--haggle"]))
    assert r == table(haggle=True)
    s = setup(r, 3)
    p, b = s.order[:2]
    k = "F03#2"
    s.players[p].cash = 1
    s.players[b].cash = 14
    v = observe(r, s, p)
    assert quote(r, v, k, b, 14, 7) == 3
    assert quote(r, v, k, b, 9, 7) == 2
    s.players[p].hand = [k]
    s.players[p].cash = 10
    assert market_ask(r, observe(r, s, p), k, 3) == 2


@pytest.mark.parametrize(
    "override",
    [
        {"appraise": 1},
        {"shifts": {}},
        {"names": {"F00": "Mystery"}},
        {"names": {"O18": ""}},
        {"amenity": True},
        {"id": ""},
    ],
)
def test_unknown_tuning_fails(override):
    with pytest.raises(ValueError):
        trial({**table().scenario["table"], **override})


def test_cautious_gift_counts_only_shortfalls_work_cannot_cover():
    from mental_rental.planner import event_value

    r = trial({**table().scenario["table"], "selfish": True})
    s = setup(r, 3)
    p, q, other, leader = s.order
    s.players[other].cash = 7
    s.players[q].cash = 3
    a = Action("Event", "O18#2", targets=(q, other))
    assert event_value(r, s, p, a, leader) == 0
    s.actions[q] = 0
    assert event_value(r, s, p, a, leader) == pytest.approx(0.16 * 3)
