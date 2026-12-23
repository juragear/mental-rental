"""Independent tabletop expectations, deliberately exercising uncommon board states."""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from itertools import combinations, permutations, product

import pytest

from mental_rental.bargaining import observe
from mental_rental.engine import (
    Action,
    check,
    eligible,
    legal_actions,
    resolve,
    score,
    settle_month,
    submit_turn,
)
from mental_rental.model import setup
from mental_rental.planner import plan, visible
from mental_rental.simulation import turn
from mental_rental.table import table
from mental_rental.territory import Key, control, keys

# From the printed table guide, not the engine definitions being tested.
ROOMS = {
    "R05": (11, 11, 12),
    "R06": (21, 21, 22, 22),
    "R07": (41, 41),
    "R08": (41, 41),
    "R09": (31, 31, 32, 32),
}
JOBS = {"R05": "O21#1", "R08": "O39#1", "R09": "O08#1"}
WORK = Action("Work")
END = Action("End")


@pytest.fixture
def rules():
    return table(haggle=True)


def put(s, k, p, room=None):
    source = next(
        pile
        for pile in [*s.decks.values(), *(v.hand for v in s.players.values())]
        if k in pile
    )
    source.remove(k)
    if room:
        s.installed[k] = p, room
    else:
        s.players[p].hand.append(k)


def check_furnishing(code):
    n = int(code[1:3])
    group, index = divmod(n - 1, 10)
    rooms = [
        ("R01", "R02", "R03", "R04"),
        ("R05",),
        ("R06",),
        ("R09",),
        ("R07", "R08"),
    ][group]
    if n in (47, 48):
        rooms = ("R08",)
    if n in (49, 50):
        rooms = ("R07",)
    if index < 5:
        cost, points, space = [(1, 1, 1), (2, 2, 1), (4, 3, 1), (3, 3, 2), (5, 4, 2)][
            index
        ]
        return rooms, cost, points, space
    return rooms, 2, 2, 2 if n in (6, 20, 27, 30, 36, 39, 50) else 1


@pytest.mark.parametrize("sale", [False, True])
def test_all_furnishings_in_every_room(rules, sale):
    cards = [k for k in rules.cards if k.startswith("F")]
    assert len(cards) == 70
    for k in cards:
        s = setup(rules, 13)
        p = s.active
        put(s, k, p)
        if sale:
            put(s, "O07#1", p)
            s = resolve(rules, s, p, Action("Event", "O07#1"))
        allowed, price, points, size = check_furnishing(k)
        assert rules.cards[k].slots == size
        cost = max(0, price - 3 * sale)
        s.players[p].cash = cost
        before = deepcopy(s)
        plays = [a for a in legal_actions(rules, s, p) if a.card == k]
        assert {a.room for a in plays} == set(allowed)
        for room in rules.rooms:
            consent = tuple(
                sorted(q for q, v in s.players.items() if q != p and v.room == room)
            )
            a = Action("Play", k, room, approvals=consent)
            if room not in allowed:
                with pytest.raises(ValueError):
                    resolve(rules, s, p, a, consent)
                continue
            if consent:
                with pytest.raises(ValueError):
                    resolve(rules, s, p, a)
            t = resolve(rules, s, p, a, consent)
            assert t.installed == {k: (p, room)}
            assert score(rules, t, p) == points and t.players[p].cash == 0
            assert t.actions[p] == 1 and t.used and legal_actions(rules, t, p) == [END]
        assert before == s
        if cost:
            s.players[p].cash -= 1
            assert not any(a.card == k for a in legal_actions(rules, s, p))


def test_two_residents_and_an_outside_owner_must_all_consent(rules):
    s = setup(rules, 2)
    p, q, h, owner = s.order
    s.players[p].room = "R02"
    s.players[q].room = s.players[h].room = "R01"
    s.players[owner].room = "R03"
    put(s, "F05#1", owner, "R01")
    put(s, "F06#1", q, "R01")
    put(s, "F04#1", p)
    check(rules, s)
    required = tuple(sorted([q, h, owner]))
    a = Action(
        "Play", "F04#1", "R01", returns=("F05#1",), mode="agreed", approvals=required
    )
    for n in range(3):
        for incomplete in combinations(required, n):
            with pytest.raises(ValueError):
                resolve(rules, s, p, a, incomplete)
    t = resolve(rules, s, p, a, required)
    assert "F05#1" in t.players[owner].hand
    assert score(rules, t, owner) == 0 and score(rules, t, p) == 3
    assert not any(a.mode == "challenge" for a in legal_actions(rules, s, p))


@pytest.mark.parametrize("room", ROOMS)
def test_shared_key_for_every_single_slot_owner_assignment(rules, room):
    s = setup(rules, 8)
    p = s.active
    card_ids = [f"F{code:02}#{1 + i % 2}" for i, code in enumerate(ROOMS[room])]
    for n in range(len(card_ids) + 1):
        for owners in product(s.order, repeat=n):
            t = deepcopy(s)
            for card, q in zip(card_ids[:n], owners, strict=True):
                put(t, card, q, room)
            check(rules, t)
            totals = {q: owners.count(q) for q in s.order}
            high = max(totals.values())
            leaders = [q for q in s.order if totals[q] == high]
            leader = leaders[0] if len(leaders) == 1 else None
            assert control(rules, t, room) == leader
            fees = range(1 if p == leader else 4)
            expected = (
                [Key(room, leader, 5, fee, False) for fee in fees] if leader else []
            )
            assert keys(rules, t, p, WORK) == expected
            t.spent_keys.append(room)
            assert not keys(rules, t, p, WORK)


@pytest.mark.parametrize("room", ROOMS)
@pytest.mark.parametrize("bonus", [False, True])
@pytest.mark.parametrize("guest", [False, True])
def test_key_payments_and_consent(rules, room, bonus, guest):
    s = setup(rules, 13)
    p, q = s.order[:2]
    owner = q if guest else p
    put(s, f"F{ROOMS[room][0]}#1", owner, room)
    s.players[p].cash = 0
    if bonus:
        put(s, "O04#1", p)
        s = resolve(rules, s, p, Action("Event", "O04#1"))
    actions = [(WORK, 10 + bonus * 3, 1, 5)]
    if room in JOBS:
        k = JOBS[room]
        put(s, k, p)
        actions.append(
            (Action("Event", k), 10 if room == "R09" else 15, int(room != "R09"), 0)
        )
        with pytest.raises(ValueError):
            resolve(rules, s, p, Action("Event", k))
    before = deepcopy(s)
    for a, gross, cost, reward in actions:
        for fee in range(4 if guest else 1):
            key = Key(room, owner, reward, fee, False)
            t = resolve(rules, s, p, a, key=key, signature=owner)
            assert t.players[p].cash == gross - fee
            assert t.players[q].cash == 8 + fee
            assert t.actions[p] == 2 - cost and t.actions[q] == 2
            assert t.spent_keys == [room]
            assert not keys(rules, t, p, WORK)
            for wrong, sign in [
                (key, ""),
                (replace(key, fee=4), owner),
                (replace(key, reward=reward + 1), owner),
            ]:
                with pytest.raises(ValueError):
                    resolve(rules, s, p, a, key=wrong, signature=sign)
    assert before == s


def capped(rules):
    s = setup(rules, 1)
    p, q = s.order[:2]
    s.players[p].cash = 25
    for k, room in (
        ("F11", "R05"),
        ("F12", "R05"),
        ("F21", "R06"),
        ("F22", "R06"),
        ("F31", "R09"),
        ("F32", "R09"),
    ):
        put(s, k + "#1", p, room)
    put(s, "F45#1", q, "R07")
    put(s, "F44#1", p)
    check(rules, s)
    return s


def test_every_marker_reuse_with_a_paid_challenge(rules):
    s = capped(rules)
    p, q = s.order[:2]
    s.spent_keys = ["R07"]
    put(s, "O07#1", p)
    s = resolve(rules, s, p, Action("Event", "O07#1"))
    s.players[p].cash = 2
    choices = [
        a
        for a in legal_actions(rules, s, p)
        if a.mode == "challenge" and a.card == "F44#1"
    ]
    assert len(choices) == 6
    for a in choices:
        victim, own = a.returns
        t = resolve(rules, s, p, a)
        assert t.players[p].cash == 0
        assert own in t.players[p].hand and victim in t.players[q].hand
        assert Counter(v[0] for v in t.installed.values()) == {p: 6}
        assert control(rules, t, "R07") == p and t.spent_keys == ["R07"]
        assert not any(k.room == "R07" for k in keys(rules, t, p, WORK))
    s.players[p].cash = 1
    assert not any(a.mode == "challenge" for a in legal_actions(rules, s, p))


def test_legacy_raider_can_return_two_distinct_items(rules):
    s = capped(rules)
    p, q = s.order[:2]
    rules.scenario["planner"]["seats"] = s.order[1:]
    t, row = turn(rules, s, p, {})
    assert row["intent"]["mode"] == "challenge"
    assert "F45#1" in t.players[q].hand
    assert len(row["intent"]["returns"]) == 2


def test_legacy_random_bot_never_commits_a_refused_job(rules):
    s = setup(rules, 43)
    p, q = s.order[:2]
    rules.scenario.update(agents={p: "random"}, tactics={q: "lockout"})
    rules.scenario["planner"]["seats"] = s.order[1:]
    put(s, "O08#1", p)
    put(s, "F31#1", q, "R09")
    assert Action("Event", "O08#1") in legal_actions(rules, s, p)
    t, _ = turn(rules, s, p, {})
    assert "O08#1" in t.players[p].hand and not t.spent_keys
    check(rules, t)


def test_unknown_free_event_is_an_illegal_action(rules):
    s = setup(rules, 1)
    commits = {}
    before = deepcopy(s)
    with pytest.raises(ValueError):
        submit_turn(rules, s, commits, "invalid", s.active, (Action("Event", "bad"),))
    assert not commits and s == before


@pytest.mark.parametrize("code,tokens,payout", [("O18", 1, 3), ("O36", 2, 5)])
@pytest.mark.parametrize("copy", [1, 2])
def test_payout_targets_and_token_shortages(rules, code, tokens, payout, copy):
    s = setup(rules, 10)
    p = s.active
    k = f"{code}#{copy}"
    put(s, k, p)
    for counts in product(range(3), repeat=4):
        s.actions = dict(zip(s.order, counts, strict=True))
        observed = {a for a in legal_actions(rules, s, p) if a.card == k}
        solo = [()] if counts[0] >= tokens else []
        teams = [
            (q,) for q in s.order[1:] if counts[0] and s.actions[q] and tokens == 2
        ]
        expected = {
            Action("Event", k, targets=pair, approvals=team)
            for pair in combinations(s.order, 2)
            for team in [*solo, *teams]
        }
        assert observed == expected
        # Every target/contributor option when all can pay, plus a shortage sample.
        if counts not in ((2, 2, 2, 2), (1, 0, 2, 0)):
            continue
        for a in observed:
            if a.approvals:
                with pytest.raises(ValueError):
                    resolve(rules, s, p, a)
            t = resolve(rules, s, p, a, a.approvals)
            assert t.discards["opportunities"] == [k] and t.used
            for seat in s.order:
                assert t.players[seat].cash == 8 + payout * (seat in a.targets)
                cost = (
                    tokens - len(a.approvals) if seat == p else int(seat in a.approvals)
                )
                assert t.actions[seat] == s.actions[seat] - cost


@pytest.mark.parametrize("sale", ["O07#1", "O50#1"])
def test_every_order_of_free_effects_with_and_without_actions(rules, sale):
    cards = ("O04#1", sale, "O08#1")
    start = setup(rules, 5)
    p, q = start.order[:2]
    put(start, "F31#1", q, "R09")
    for k in ["O07#1", "O50#1", "O04#1", "O08#1", "F13#1"]:
        put(start, k, p)
    for order in permutations(cards):
        for n in range(3):
            s = deepcopy(start)
            s.actions[p] = n
            for k in order:
                key = Key("R09", q, 0, 3, False) if k == "O08#1" else None
                s = resolve(
                    rules, s, p, Action("Event", k), key=key, signature=q if key else ""
                )
            assert s.players[p].cash == 15 and s.players[q].cash == 11
            assert s.actions[p] == n and s.active == p and not s.used
            assert s.spent_keys == ["R09"]
            opts = legal_actions(rules, s, p)
            assert not any(a.card in ("O07#1", "O50#1") for a in opts)
            if n:
                assert resolve(rules, s, p, WORK).players[p].cash == 23
                assert (
                    resolve(rules, s, p, Action("Play", "F13#1", "R05")).players[p].cash
                    == 14
                )
            else:
                assert opts == [END]
                assert resolve(rules, s, p, END).active == q


GOAL_FIXTURES = {
    "O04": (("F41#1", "R08"),),
    "O07": (("F21#1", "R06"),),
    "O08": (("F41#1", "R07"),),
    "O18": (("F41#1", "R07"), ("F42#1", "R07")),
    "O21": (("F16#1", "R05"),),
    "O36": (("F11#1", "R05"), ("F21#1", "R06")),
    "O39": (("F11#1", "R05"), ("F21#1", "R06"), ("F31#1", "R09")),
    "O50": (("F16#1", "R05"), ("F17#1", "R05")),
}


def test_every_opportunity_can_bank_only_after_meeting_its_goal(rules):
    cards = [k for k in rules.cards if k.startswith("O")]
    assert len(cards) == 10
    for k in cards:
        s = setup(rules, 13)
        p, q = s.order[:2]
        s.players[p].cash = 13
        s.round = 2
        s.seat = 4
        s.actions = dict.fromkeys(s.order, 0)
        put(s, k, p)
        code = k[:3]
        for item, room in GOAL_FIXTURES[code]:
            assert not eligible(rules, s, p, k)
            with pytest.raises(ValueError):
                settle_month(rules, s, {p: k})
            put(s, item, q if code == "O18" and item == "F42#1" else p, room)
        if code == "O50":
            s.players[p].cash = 12
            with pytest.raises(ValueError):
                settle_month(rules, s, {p: k})
            s.players[p].cash = 13
        t, _ = settle_month(rules, s, {p: k})
        assert t.players[p].banked == [k] and t.players[p].cash == 6
        assert score(rules, t, p) - score(rules, s, p) == (
            3 if code in ("O04", "O36", "O39", "O50") else 2
        )
        assert k not in t.discards["opportunities"] and k not in t.players[p].hand


def test_only_spent_opportunities_recycle(rules):
    s = setup(rules, 7)
    p, q = s.order[:2]
    for k in list(s.decks["opportunities"]):
        put(s, k, q)
    for k in ("O04#1", "O07#1", "O18#1", "O21#1"):
        put(s, k, p)
    put(s, "F16#1", p, "R05")
    s = resolve(rules, s, p, Action("Event", "O04#1"))
    s = resolve(rules, s, p, Action("Event", "O07#1"))
    draw = Action("Draw", mode="opportunities")
    assert draw not in legal_actions(rules, s, p)
    s = resolve(rules, s, p, Action("Event", "O18#1", targets=(p, q)))
    s = resolve(rules, s, p, END)
    s = resolve(rules, s, q, draw)
    assert s.players[q].hand[-1] == "O18#1" and not s.discards["opportunities"]
    s.round, s.seat, s.used = 2, 4, False
    s.actions = dict.fromkeys(s.order, 0)
    s.spent_keys = ["R05"]
    t, _ = settle_month(rules, s, {p: "O21#1"})
    assert not t.spent_keys and not t.active_events
    assert set(t.discards["opportunities"]) == {"O04#1", "O07#1"}
    assert t.actions == dict.fromkeys(s.order, 2)
    a = resolve(rules, t, q, draw)
    b = resolve(rules, t, q, draw)
    assert a == b and a.players[p].banked == ["O21#1"]
    assert {a.players[q].hand[-1], *a.decks["opportunities"]} == {"O04#1", "O07#1"}


def test_hidden_deck_hand_and_seed_permutations_cannot_steer_the_planner(rules):
    for seed in range(12):
        s = setup(rules, seed)
        p = s.active
        hidden = deepcopy(s)
        cards = [list(hidden.players[q].hand) for q in s.order[1:]]
        for q, hand in zip(s.order[1:], cards[1:] + cards[:1], strict=True):
            hidden.players[q].hand = hand
        for pile in hidden.decks.values():
            pile.reverse()
        hidden.streams.seed += 13
        hidden.game_id = "private"
        before = deepcopy(s)
        check(rules, hidden)
        assert visible(s, p) == visible(hidden, p)
        assert observe(rules, s, p) == observe(rules, hidden, p)
        choices = legal_actions(rules, s, p)
        assert choices == legal_actions(rules, hidden, p)
        assert plan(rules, s, p, choices) == plan(rules, hidden, p, choices)
        assert before == s


def seating_options(capacity):
    """Every ordered full-room packing by 1- and 2-slot pieces."""
    for size in range(1, capacity + 1):
        for widths in product((1, 2), repeat=size):
            if sum(widths) == capacity:
                yield widths


def expected_returns(s, incoming, widths, owners):
    indices = [i for i, size in enumerate(widths) if size == 1]
    groups = [(i,) for i, size in enumerate(widths) if size >= incoming]
    if incoming == 2:
        groups.extend(combinations(indices, 2))
    result = set()
    items = list(s.installed)
    for group in groups:
        cards = tuple(sorted(items[i] for i in group))
        required = tuple(sorted({owners[i] for i in group} - {s.active}))
        result.add(("agreed", cards, required))
        if len(cards) == 1 and len(set(owners)) == 1 and s.active != owners[0]:
            result.add(("challenge", cards, ()))
    return result


@pytest.mark.parametrize("room", ROOMS)
def test_every_full_shared_room_packing_and_owner_permutation(rules, room):
    n = len(ROOMS[room])
    start = setup(rules, 2)
    p = start.active
    first = ROOMS[room][0]
    singles = [f"F{first + i // 2:02}#{i % 2 + 1}" for i in range(n + 1)]
    doubles = [f"F{first + 3 + i // 2:02}#{i % 2 + 1}" for i in range(n // 2 + 1)]
    for k in (singles[-1], doubles[-1]):
        put(start, k, p)
    cases = 0
    for widths in seating_options(n):
        for owners in product(start.order, repeat=len(widths)):
            s = deepcopy(start)
            pieces = {1: iter(singles), 2: iter(doubles)}
            for width, owner in zip(widths, owners, strict=True):
                put(s, next(pieces[width]), owner, room)
            check(rules, s)
            totals = Counter()
            for width, owner in zip(widths, owners, strict=True):
                totals[owner] += width
            top = [q for q in owners if totals[q] == max(totals.values())]
            assert control(rules, s, room) == (top[0] if len(set(top)) == 1 else None)
            options = legal_actions(rules, s, p)
            for size, k in enumerate((singles[-1], doubles[-1]), 1):
                actual = {
                    (a.mode, a.returns, a.approvals)
                    for a in options
                    if a.card == k and a.room == room
                }
                assert actual == expected_returns(s, size, widths, owners)
                cases += 1
    assert cases == 2 * {2: 20, 3: 96, 4: 464}[n]
