import pytest
from mental_rental.five_live import FiveTable
from mental_rental.moving import FOUR, CLOSED, FIVE, setup, view, inspect_rent


def test_chore_shift_reopens_room_and_pays_only_its_cleaner():
    from mental_rental.moving import CHORES, OPENERS, bill, clean

    for variant, wage in ((OPENERS, 0), (CHORES, 4)):
        game = setup(301100, variant)
        game.rooms[0].dirty = game.rooms[1].dirty = True
        table = FiveTable(game=game)
        table.submit(0, "clean Lounge")
        assert table.game.cash == [8 + wage, 8, 8, 8]
        assert bill(table.game) == 44
        assert table.turn == 1
        clean(table.game, 0, 1)
        assert table.game.cash[0] == 8 + wage
        assert bill(table.game) == 36
        with pytest.raises(ValueError):
            table.submit(1, "clean Lounge")


def test_eight_weeks_uses_a_known_deadline_without_early_notice():
    from mental_rental.moving import EIGHT_WEEKS

    game = setup(301100, EIGHT_WEEKS)
    assert game.last_week == 8
    game.owns[0].extend(game.stack.pop() for _ in range(4))
    game.cash = [18] * 4
    game = inspect_rent(game, [9] * 4, [9] * 4)
    assert not game.result and game.last_week == 8
    assert not any(event["event"] == "notice" for event in game.logs)
    game.week = 8
    assert inspect_rent(game, [9] * 4, [9] * 4).result == "Mina"


def test_economy_variants_change_one_income_or_rent_value():
    from mental_rental.moving import (
        LAST_CLAIM_PAY,
        ROOM_HOSTS_PAY,
        ROOM_HOSTS_CREDIT,
        LIGHT_MESS,
        LOWER_RENT,
        MIDDLE_PAY,
        OPENERS,
        bill,
        place,
    )

    for variant, rent, payout, mess in (
        (OPENERS, 36, 4, 8),
        (LOWER_RENT, 32, 4, 8),
        (MIDDLE_PAY, 36, 6, 8),
        (LAST_CLAIM_PAY, 36, 6, 8),
        (ROOM_HOSTS_PAY, 36, 6, 8),
        (ROOM_HOSTS_CREDIT, 36, 6, 8),
        (LIGHT_MESS, 36, 4, 4),
    ):
        game = setup(301100, variant)
        assert view(game, 0).base_share == rent // 4
        assert bill(game) == rent
        room = game.rooms[0]
        room.placed.append(game.raw(1)[0])
        item = room.need()
        game.deck.remove(item)
        game.hands[0].append(item)
        place(game, 0, 0, item)
        assert game.cash[0] == 8 + payout
        game.rooms[1].dirty = True
        assert bill(game) == rent + mess
    assert setup(301100, ROOM_HOSTS_PAY).last_week == 8
    assert setup(301100, ROOM_HOSTS_CREDIT).last_week == 8


@pytest.mark.parametrize("scenario", ["host", "missing", "ordinary"])
def test_finishing_both_items_gives_up_the_middle_payment(scenario):
    from mental_rental.moving import HOST, OPENERS, CARDS, audit

    table = FiveTable(game=setup(301100, OPENERS if scenario == "ordinary" else HOST))
    game = table.game
    room = game.rooms[0]
    room.placed.append(game.raw(1)[0])
    second = room.need()
    third = CARDS[room.card]["Third"]
    if scenario == "missing":
        for _ in range(game.hands[0].count(third)):
            game.discard(0, third)
    for item in (second,) if scenario == "missing" else (second, third):
        game.deck.remove(item)
        game.hands[0].append(item)
    if scenario == "host":
        table.submit(0, "play Lounge both")
        assert table.turn == 1
        assert table.game.cash[0] == 8
        assert table.game.ip[0] == 1
        assert table.game.rooms[0].dirty
    else:
        with pytest.raises(ValueError):
            table.submit(0, "play Lounge both")
        assert table.turn == 0
        assert table.game.rooms[0].placed == room.placed
    audit(table.game)


def test_encore_moves_a_title_and_leaves_all_earned_abilities():
    from mental_rental.moving import ENCORE, CARDS, SEATS, audit, place

    game = setup(301100, ENCORE)
    groups = ([f"{n}E", f"{n}G", f"{n}L"] for n in range(1, 21))
    recipe = next(cards for cards in groups if all(key in game.stack for key in cards))
    for room, seat, card in zip(range(3), (0, 0, 1), recipe):
        game.stack.remove(card)
        game.stack.append(game.rooms[room].card)
        game.rooms[room].card = card
        if room:
            assert view(game, seat).room_title_holders[room] == 0
        for _ in range(3):
            item = game.rooms[room].need()
            if item not in game.hands[seat]:
                game.deck.remove(item)
                game.hands[seat].append(item)
            place(game, seat, room, item)
        assert game.ip == [int(p == seat) for p in SEATS]
        audit(game)
    assert game.owns[0][1:] == recipe[:2]
    assert game.owns[1][1:] == recipe[2:]
    assert game.titles == {CARDS[recipe[0]]["Recipe"]: 1}
    assert inspect_rent(game, game.cash, game.cash).ip == [0, 1, 0, 0]


def test_latest_claim_breaks_a_tie_after_rent_without_erasing_eviction():
    from mental_rental.moving import LAST_CLAIM, OPENERS

    for variant, winner in ((LAST_CLAIM, "Jules"), (OPENERS, "Mina")):
        game = setup(301100, variant)
        game.week = game.last_week
        for p in (0, 1):
            game.owns[p].append(game.stack.pop())
            game.record(p, "finish", card=game.owns[p][-1])
        game.cash = [20] * 4
        new_game = inspect_rent(game, [20, 0, 8, 8], [20, 0, 8, 8])
        assert new_game.result == winner
        assert new_game.cash == [0, 20, 12, 12]
        game.strikes = 2
        assert inspect_rent(game, [20, 0, 0, 0], [20, 0, 0, 0]).result == "Eviction"


def test_encore_late_stacks_gaining_players_over_losing_players():
    from mental_rental.moving import ENCORE_LATE, title_stack

    g = setup(301100, ENCORE_LATE)
    g.week = g.last_week
    for owner, former in ((1, None), (0, None), (0, None), (2, 0), (1, 1)):
        g.record(owner, "title", previous=former)
    stack = title_stack(g.logs)
    assert stack[2] > stack[1] > stack[0]
    g.ip = [1, 1, 1, 0]
    g.cash = [20] * 4
    assert inspect_rent(g, [20, 8, 0, 8], [20, 8, 0, 8]).result == "Frankie"


def test_encore_late_change_partners_moves_items_but_no_claim_cards():
    from mental_rental.moving import ENCORE_LATE

    game = setup(301106, ENCORE_LATE)
    game.stack.remove("13L")
    game.stack.append(game.owns[2][0])
    game.owns[2][0] = "13L"
    table = FiveTable(game=game)
    all_powers = [hand.copy() for hand in game.owns]
    before_actor, before_guest = len(game.hands[2]), len(game.hands[3])
    table.submit(2, "use 13L Kit Blanket")
    assert table.game.owns == all_powers
    assert len(table.game.hands[2]) == before_actor + 1
    assert len(table.game.hands[3]) == before_guest + 3
    assert table.game.cash == [8] * 4


def test_room_hosts_changes_when_a_different_activity_finishes_in_that_room():
    from mental_rental.moving import CARDS, ROOM_HOSTS, audit, clean, place

    game = setup(301106, ROOM_HOSTS)
    original = game.rooms[0].card
    for p in (0, 1):
        for _ in range(3):
            item = game.rooms[0].need()
            if item not in game.hands[p]:
                game.deck.remove(item)
                game.hands[p].append(item)
            place(game, p, 0, item)
        assert game.titles == {"Lounge": p}
        assert view(game, p).room_title_holders[0] == p
        assert sum(game.ip) == 1
        if not p:
            clean(game, p, 0)
            assert CARDS[original]["Recipe"] != CARDS[game.rooms[0].card]["Recipe"]
    assert original in game.owns[0]
    audit(game)


@pytest.mark.parametrize(
    "credited", ["moving-out-05.9-rent-pot", "moving-out-05.9-room-hosts-credit"]
)
def test_rent_pot_carries_only_the_amount_after_the_bill(credited):
    from mental_rental.moving import audit, bill

    game = setup(301100, credited)
    for seat in range(4):
        game.earn(seat, 12)
    after = inspect_rent(game, [12, 10, 9, 13], [9] * 4)
    assert game.rent_credit == 0
    assert after.rent_credit == 8 and bill(after) == 28
    assert after.cash == [8, 10, 11, 7] and after.opener == 3
    audit(after)
    exact = inspect_rent(after, [7] * 4, [7] * 4)
    assert bill(exact) == 36 and exact.rent_credit == 0 and exact.strikes == 0
    short = inspect_rent(after, [6] * 4, [6] * 4)
    assert bill(short) == 36 and short.rent_credit == 0 and short.strikes == 1


@pytest.mark.parametrize("ability, response", [("12L", "refuse"), ("17L", "give")])
def test_named_ability_requests_use_the_other_players_choice(ability, response):
    from mental_rental.moving import LAST_CLAIM, audit

    game = setup(301106, LAST_CLAIM)
    previous = next(zone for zone in (game.stack, *game.owns) if ability in zone)
    previous[previous.index(ability)] = game.owns[2][0]
    game.owns[2][0] = ability
    requested = game.hands[3][0]
    guest_hand = game.hands[3].copy()
    table = FiveTable(game=game)
    table.submit(2, f"use {ability} ask {requested.replace(' ', '_')} Kit")
    assert table.turn == 0 and table.request is not None
    assert table.game.hands[3] == guest_hand
    with pytest.raises(ValueError):
        table.submit(0, response)
    table.submit(3, response)
    assert table.request is None
    if response == "give":
        assert table.game.cash == [8, 8, 6, 10]
        assert len(table.game.hands[3]) == len(guest_hand) - 1
    else:
        assert ", ".join(guest_hand) in table.info(2)
        assert ", ".join(guest_hand) not in table.info(0)
        assert table.game.hands[3] == guest_hand
    audit(table.game)


def test_declining_an_invitation_leaves_at_most_the_normal_opening_bonus():
    from mental_rental.moving import ENCORE

    t = FiveTable(game=setup(301106, ENCORE))
    t.submit(2, "play Lounge")
    t.submit(3, "use 20G Frankie")
    t.submit(2, "decline")
    assert t.turn == 1 and t.bonus == 3 and t.opening_bonus
    with pytest.raises(ValueError):
        t.submit(3, "work")
    t.submit(3, "play Kitchen Frankie")
    assert t.turn == 2 and t.bonus == -1


@pytest.mark.parametrize("redraw", ["", " Blanket", " Blanket Blanket"])
def test_meal_prep_can_leave_bathroom_items_or_redraw_a_chosen_item(redraw):
    from mental_rental.moving import ENCORE

    game = setup(301106, ENCORE)
    game.stack.remove("4G")
    game.stack.append(game.owns[2][0])
    game.owns[2][0] = "4G"
    game.deck.remove("Pizza")
    game.hands[2].append("Pizza")
    table = FiveTable(game=game)
    cmd = "use 4G Bathroom redraw" + redraw
    if redraw == " Blanket Blanket":
        with pytest.raises(ValueError):
            table.submit(2, cmd)
        assert table.game.rooms[5].placed == []
    else:
        table.submit(2, cmd)
        assert table.game.rooms[5].placed == ["Pizza"]
        assert table.game.cash[2] == 10
        assert table.game.waste.count("Blanket") == int(bool(redraw))


@pytest.mark.parametrize("variant", [CLOSED, FOUR])
def test_four(variant):
    g = setup(301100, variant)
    g.cash = [29] * 4
    g.owns[0].extend(g.stack.pop() for _ in range(3))
    assert not inspect_rent(g, [9] * 4, [9] * 4).result
    g.owns[0].append(g.stack.pop())
    assert inspect_rent(g, [9] * 4, [9] * 4).result == "Mina"
    assert not inspect_rent(g, [10, 9, 9, 9], [9] * 4).result
    assert not inspect_rent(g, [8] * 4, [9] * 4).result


def test_visible_cash_sealed_rent():
    for variant in (CLOSED, FIVE):
        assert not view(setup(301100, variant), 0).balances
    t = FiveTable(game=setup(301100, FOUR))
    assert "Community lunch" not in t.info(0)
    for _ in range(2):
        for i in range(4):
            t.submit(i, "work")
    assert view(t.game, 0).balances == (24,) * 4
    assert "'Kit': 24" in t.info(0)
    prior = t.info(0)
    t.submit(3, "rent 12")
    assert prior == t.info(0)
    for i in range(3):
        t.submit(i, "rent 8")
    assert view(t.game, 0).balances == (16, 16, 16, 12)


def test_copy_requires_public_power_and_pays_for_both_placements():
    t = FiveTable(game=setup(301100, FOUR))
    g = t.game
    for player, key in [(0, "1L"), (1, "6G")]:
        index = g.stack.index(key)
        g.stack[index], g.owns[player][0] = g.owns[player][0], g.stack[index]
    with pytest.raises(ValueError):
        t.submit(0, "use 1L 6G Garden")
    g.seen.add("6G")
    t.submit(0, "use 1L 6G Garden")
    assert g.rooms[2].placed == ["Blanket", "Fairy lights"]
    assert g.cash[0] == 4 and "1L" in g.seen


@pytest.mark.parametrize(
    "reserve, variant", [(0, "moving-out-05.9-keys"), (10, "moving-out-05.9-lease")]
)
def test_deadline_rules(reserve, variant):
    g = setup(301100, variant)
    g.cash = [9 + reserve, 9, 9, 9]
    for _ in range(3):
        g.owns[0].append(g.stack.pop())
    assert not inspect_rent(g, [9] * 4, [9] * 4).result
    g.week = 10
    assert inspect_rent(g, [9] * 4, [9] * 4).result == "Mina"
    g.strikes = 2
    assert inspect_rent(g, [0] * 4, [9] * 4).result == "Eviction"
    g.owns[0].append(g.stack.pop())
    g.week = 7
    g.strikes = 1
    assert inspect_rent(g, [9] * 4, [9] * 4).result == "Mina"
    assert not inspect_rent(g, [8, 9, 9, 9], [9] * 4).result
    if reserve:
        assert not inspect_rent(g, [10, 9, 9, 9], [9] * 4).result


def test_last_inspection_uses_the_normal_strike_rule():
    from mental_rental.moving import KEYS

    g = setup(301100, KEYS)
    g.week = 10
    assert inspect_rent(g, [0] * 4, [0] * 4).result == "Timeout"
    for p in (0, 1):
        g.owns[p].append(g.stack.pop())
    assert inspect_rent(g, [0] * 4, [0] * 4).result == "Jules"
    assert inspect_rent(g, [0, 1, 0, 0], [0] * 4).result == "Mina"
    g.strikes = 2
    assert inspect_rent(g, [0] * 4, [0] * 4).result == "Eviction"


def test_room_and_chore_rewards():
    from mental_rental.moving import NEIGHBORS, RESET, Room, place

    g = setup(301100, NEIGHBORS)
    g.rooms[0] = Room("1E", ["DVD"])
    g.hands[0].append("Projector")
    size = len(g.hands[0])
    place(g, 0, 0, "Projector")
    assert len(g.hands[0]) == size + 1

    g.rooms[2] = Room("2E", ["Guitar"])
    g.hands[0].append("Speakers")
    g.waste = ["Pizza"]
    place(g, 0, 2, "Speakers")
    assert "Pizza" in g.hands[0] and not g.waste

    t = FiveTable(game=setup(301100, RESET))
    t.game.rooms[3].dirty = True
    t.game.waste.append(t.game.deck.pop())
    taken = t.game.waste[-1]
    count = t.game.hands[0].count(taken)
    t.submit(0, "clean Garage")
    assert t.game.hands[0].count(taken) == count + 1 and not t.game.waste


def test_revised_abilities():
    from mental_rental.moving import REHEARSAL
    from mental_rental.moving_five import Move, execute, options
    from test_five import sample

    g = sample("3L")
    g.variant = REHEARSAL
    swap = options(view(g, 0), "3L")[0]
    execute(g, 0, "3L", swap, 1)
    assert g.rooms[swap.room].placed == [swap.item]
    assert not g.rooms[swap.other].placed
    g.rooms[3].dirty = True
    execute(g, 0, "5G", Move(3, other=4), 1)
    assert not g.dirty()
    g.hands[0].append("Popcorn")
    assert any(m.room != 0 for m in options(view(g, 0), "1G"))
    g.hands[0] = [item for item in g.hands[0] if item != "Popcorn"]
    assert not options(view(g, 0), "1G")


def test_inspection_charges_before_resetting_mess():
    from mental_rental.moving import INSPECTION, bill

    g = setup(301100, INSPECTION)
    g.cash = [11] * 4
    g.rooms[0].dirty = True
    first_activity = g.rooms[0].card
    assert bill(g) == 44
    t = inspect_rent(g, [9] * 4, [9] * 4)
    rent, cleanup = t.logs[-2:]
    assert rent["bill"] == 44 and t.strikes == 1
    assert cleanup["event"] == "inspection_clean"
    assert bill(t) == 36 and t.rooms[0].card == first_activity
    assert g.rooms[0].dirty


def test_rent_tiebreak_reuses_the_amount_revealed_at_inspection():
    from mental_rental.moving import BOND, INSPECTION

    g = setup(301100, BOND)
    g.week = 10
    g.cash = [30, 20, 10, 10]
    for p in (0, 1):
        g.owns[p].append(g.stack.pop())
    paid = [9, 11, 8, 8]
    assert inspect_rent(g, paid, paid).result == "Jules"
    g.variant = INSPECTION
    assert inspect_rent(g, paid, paid).result == "Mina"
    g.variant = BOND
    g.strikes = 2
    assert inspect_rent(g, [9, 11, 8, 7], paid).result == "Eviction"


def test_notice_gives_everyone_a_full_response_week():
    from mental_rental.moving import NOTICE

    g = setup(301101, NOTICE)
    g.week = 6
    g.cash = [30] * 4
    g.owns[0].extend(g.stack.pop() for _ in range(4))
    last_week = inspect_rent(g, [9] * 4, [9] * 4)
    assert not last_week.result
    assert last_week.week == last_week.last_week == 7
    assert last_week.logs[-1]["event"] == "notice"
    last_week.owns[1].extend(last_week.stack.pop() for _ in range(4))
    assert inspect_rent(last_week, [8, 12, 8, 8], [9] * 4).result == "Jules"

    # Falling short at notice does not postpone the final week.
    short = inspect_rent(g, [8] * 4, [9] * 4)
    assert short.strikes == 1 and short.last_week == 7
    g.week = 9
    assert inspect_rent(g, [9] * 4, [9] * 4).last_week == 10
    g.strikes = 2
    assert inspect_rent(g, [0] * 4, [9] * 4).result == "Eviction"


@pytest.mark.parametrize("room", range(6))
def test_second_item_pays_the_same_in_each_room(room):
    from mental_rental.moving import CARDS, ROOMS, SHARED, SLOTS

    t = FiveTable(game=setup(301101, SHARED))
    g = t.game
    b = g.rooms[room]
    recipe = CARDS[b.card]
    for key in SLOTS[:2]:
        name = recipe[key]
        if name not in g.hands[1]:
            g.deck.remove(name)
            g.hands[1].append(name)
        if key == "First":
            g.hands[1].remove(name)
            b.placed.append(name)
    prior = g.cash.copy()
    t.submit(1, "play " + ROOMS[room])
    assert g.cash == [prior[0], prior[1] + 4, *prior[2:]]
    assert b.placed == [recipe["First"], recipe["Second"]]


def test_live_ability_text_matches_the_current_rules():
    from mental_rental.moving import NOTICE, REHEARSAL
    from mental_rental.moving_five import TEXT, REVISED_TEXT

    for variant, expected in [(NOTICE, TEXT), (REHEARSAL, {**TEXT, **REVISED_TEXT})]:
        t = FiveTable(game=setup(301101, variant))
        t.game.owns[0] = list(expected)
        info = t.info(0)
        assert "completions {" in info
        for name, description in expected.items():
            line = next(
                s for s in info.splitlines() if s.startswith("Mina " + name + " ")
            )
            assert line.endswith(description)


def test_sponsored_post_sends_item_to_named_rival():
    from mental_rental.moving import SHARED

    t = FiveTable(game=setup(301101, SHARED))
    g = t.game
    assert g.rooms[3].card == "7E"
    g.rooms[3].card, g.owns[1][0] = g.owns[1][0], g.rooms[3].card
    if "Camera" not in g.hands[1]:
        g.deck.remove("Camera")
        g.hands[1].append("Camera")
    before = [len(h) for h in g.hands]
    t.submit(1, "use 7E to Kit")
    assert [len(h) for h in g.hands] == [
        before[0],
        before[1] - 1,
        before[2],
        before[3] + 1,
    ]
    assert g.cash[1] == 18 and "7E" in g.seen


def test_pack_light_is_private_and_respects_selected_order():
    from mental_rental.moving import SHARED, audit

    g = setup(301101, SHARED)
    t = FiveTable(game=g)
    assert g.rooms[1].card == "5L"
    g.rooms[1].card, g.owns[1][0] = g.owns[1][0], g.rooms[1].card
    preview = tuple(reversed(g.deck[-5:]))
    old = g.hands[1].copy()
    t.submit(1, "use 5L")
    assert "Pack Light preview" in t.info(1)
    assert "Pack Light preview" not in t.info(0)
    with pytest.raises(ValueError):
        t.submit(2, "pick 1 2 3 4 5")
    with pytest.raises(ValueError):
        t.submit(1, "pick 5 1 1 4 3")
    t.submit(1, "pick 5 1 2 4 3")
    assert g.hands[1] == old + [preview[4], preview[0]]
    assert tuple(reversed(g.deck[-3:])) == (preview[1], preview[3], preview[2])
    audit(g)


def test_ensemble_allows_sound_and_stash_placement():
    from mental_rental.moving import ENSEMBLE, Room
    from mental_rental.moving_five import Move, execute, options
    from test_five import sample

    g = sample("2L")
    g.variant = ENSEMBLE
    g.rooms[0] = Room("2E")
    assert Move(0, "Microphone") in options(view(g, 0), "2L")
    execute(g, 0, "2L", Move(0, "Microphone"), 1)
    assert g.rooms[0].placed == ["Microphone"]
    g.waste = ["Drinks"]
    assert Move(1, "Drinks") in options(view(g, 0), "16L")
    execute(g, 0, "16L", Move(1, "Drinks"), 1)
    assert g.rooms[1].placed == ["Drinks"] and not g.waste
    bad = Move(2, "Camera")
    with pytest.raises(ValueError):
        execute(g, 0, "2L", bad, 1)


def test_combo_turn_allows_one_slot_after_nonplacement_ability():
    from mental_rental.moving import COMBO_TURNS

    t = FiveTable(game=setup(301100, COMBO_TURNS))
    g = t.game
    g.deck.remove("Drinks")
    g.hands[0].append("Drinks")
    t.submit(0, "use 11E")
    assert t.bonus == 0 and t.turn == 0
    t.submit(0, "play Garage")
    assert t.bonus == -1 and t.turn == 1
    assert g.rooms[3].placed == ["DVD"]
    with pytest.raises(ValueError):
        t.submit(0, "play Garden")


def test_combo_turn_cannot_place_twice_using_a_placement_ability():
    from mental_rental.moving import COMBO_TURNS

    t = FiveTable(game=setup(301100, COMBO_TURNS))
    g = t.game
    i = g.stack.index("6G")
    g.stack[i], g.owns[0][0] = g.owns[0][0], g.stack[i]
    t.submit(0, "use 6G Garden")
    assert g.rooms[2].placed == ["Blanket", "Fairy lights"]
    assert t.bonus == -1 and t.turn == 1


@pytest.mark.parametrize(
    "variant", ["moving-out-05.9-choice-finish", "moving-out-05.9-open-door-choice"]
)
def test_alternate_finisher_matches_only_in_the_final_slot(variant):
    from mental_rental.moving import matching

    g = setup(301100, variant)
    t = FiveTable(game=g)
    assert matching(g, 3) == ("DVD",)
    g.rooms[2], g.rooms[3] = g.rooms[3], g.rooms[2]
    room = g.rooms[2]
    for item in ("DVD", "Projector"):
        g.deck.remove(item)
        room.placed.append(item)
    assert matching(g, 2) == ("Popcorn", "Drinks")
    g.deck.remove("Drinks")
    g.hands[0].append("Drinks")
    assert "Popcorn or Drinks" in t.info(0)
    with pytest.raises(ValueError):
        t.submit(0, "play Garden Camera")
    t.submit(0, "play Garden Drinks")
    assert g.ip[0] == 1 and g.rooms[2].dirty


@pytest.mark.parametrize("response", ["buy", "decline"])
def test_mystery_prize_uses_a_real_recipient_decision(response):
    from mental_rental.moving import COMBO_TURNS, audit

    g = setup(301103, COMBO_TURNS)
    t = FiveTable(game=g)
    g.opener = 2
    hidden = g.hands[2][0]
    claim = next(k for k in ("Camera", "Blanket") if k != hidden)
    before = g.hands[1].count(hidden)
    t.submit(2, f"use 14L offer {hidden.replace(' ', '_')} {claim} Jules")
    assert t.turn == 0
    assert f"a face-down {claim}" in t.info(1)
    assert t.prize and t.prize[2] == hidden
    with pytest.raises(ValueError):
        t.submit(0, "buy")
    t.submit(1, response)
    assert t.prize is None
    assert g.cash[1] == 8 - 2 * int(response == "buy")
    assert g.hands[1].count(hidden) == before + int(response == "buy")
    audit(g)


def test_live_peek_results_are_private_to_the_actor():
    t = FiveTable()
    t.game.notes[0].append("Guitar")
    assert "Your private peeks Guitar" in t.info(0)
    assert "Your private peeks" not in t.info(1)


def test_last_slice_buyer_controls_the_sale():
    from mental_rental.moving import FIVE_NOTICE, audit

    t = FiveTable(game=setup(301104, FIVE_NOTICE))
    g = t.game
    item = g.hands[0][0]
    t.submit(0, f"use 4L offer {item.replace(' ', '_')} Jules 3")
    assert t.turn == 0 and t.prize
    assert f"offers {item} to Jules for $3" in t.info(1)
    t.submit(1, "buy")
    assert g.cash[:2] == [11, 5]
    assert g.hands[1].count(item) > 0
    assert t.bonus == 0 and t.turn == 0
    t.submit(0, "pass")
    assert t.bonus == -1 and t.turn == 1
    audit(g)


def test_opening_bonus_cannot_take_an_existing_setup():
    from mental_rental.moving import OPENERS

    t = FiveTable(game=setup(301100, OPENERS))
    g = t.game
    for name in ("Drinks", "Fairy lights"):
        g.deck.remove(name)
        if name == "Fairy lights":
            g.rooms[2].placed.append("Blanket")
            g.deck.remove("Blanket")
        g.hands[0].append(name)
    t.submit(0, "use 11E")
    assert t.opening_bonus
    with pytest.raises(ValueError):
        t.submit(0, "play Garden")
    t.submit(0, "play Garage")
    assert not t.opening_bonus and t.turn == 1


def test_room_hosts_powers_change_eligible_items_and_preserve_old_edges():
    from dataclasses import replace

    from mental_rental.moving import ROOM_HOSTS_POWERS
    from mental_rental.moving_five import Move, options

    state = view(setup(301112, ROOM_HOSTS_POWERS), 0)
    state = replace(
        state,
        needs=("Pizza", "Blanket", "Guitar", "Guitar", "DVD", ""),
        hand=("Pizza", "Drinks", "Popcorn", "Camera"),
        slots=(1, 1, 0, 1, 2, 0),
    )
    original = replace(state, social_powers=False)
    assert set(options(state, "1G")) == {Move(r, "Popcorn") for r in (0, 2, 4)}
    assert options(original, "1G") == [Move(0, "Popcorn")]
    assert set(options(state, "7G")) == {
        Move(1, item) for item in ("Pizza", "Drinks", "Popcorn")
    }
    assert options(original, "7G") == [Move(1, "Pizza")]


def test_workshop_pays_for_host_and_gives_the_named_guest_an_item():
    from mental_rental.moving import ROOM_HOSTS_CREDIT, ROOM_HOSTS_POWERS
    from mental_rental.moving_five import Move, execute
    from test_five import sample

    for variant, pay, draws in ((ROOM_HOSTS_POWERS, 8, 1), (ROOM_HOSTS_CREDIT, 6, 0)):
        game = sample("13E")
        game.variant = variant
        game.hands[0].append("Fairy lights")
        original = [h.copy() for h in game.hands]
        cash = game.cash[0]
        execute(game, 0, "13E", Move(), 2)
        assert "Fairy lights" in game.hands[0]
        assert game.cash[0] == cash + pay
        assert [len(h) - len(before) for h, before in zip(game.hands, original)] == [
            1,
            0,
            draws,
            0,
        ]


@pytest.mark.parametrize("action", ["work", "middle", "opening"])
def test_open_door_can_start_once_after_an_action(action):
    from mental_rental.moving import CARDS, OPEN_DOOR, audit

    game = setup(301112, OPEN_DOOR)
    lounge, kitchen = game.rooms[:2]
    if action == "middle":
        first = CARDS[lounge.card]["First"]
        game.deck.remove(first)
        lounge.placed.append(first)
    for room in (lounge, kitchen):
        need = room.need()
        if need not in game.hands[0]:
            game.deck.remove(need)
            game.hands[0].append(need)
    table = FiveTable(game=game)
    table.submit(0, "work" if action == "work" else "play Lounge")
    if action == "opening":
        assert table.turn == 1
        assert table.bonus == -1
    else:
        assert table.turn == 0 and table.bonus == 0 and table.opening_bonus
        if action == "middle":
            with pytest.raises(ValueError):
                table.submit(0, "play Lounge")
        table.submit(0, "play Kitchen Jules")
        assert table.turn == 1 and table.bonus == -1
        assert len(kitchen.placed) == 1
    audit(game)


def test_downsizing_accepts_named_cost_and_rejects_using_played_item_as_cost():
    from mental_rental.moving import CARDS, OPEN_DOOR_FORTY, audit

    game = setup(301100, OPEN_DOOR_FORTY)
    old = next(zone for zone in [game.stack, *game.owns] if "19G" in zone)
    old[old.index("19G")] = game.owns[0][0]
    game.owns[0][0] = "19G"
    played, first, second = "DVD", "Blanket", "Pizza"
    for item in (played, first, second):
        if item not in game.hands[0]:
            game.deck.remove(item)
            game.hands[0].append(item)
    expected = CARDS[game.rooms[0].card]["First"]
    table = FiveTable(game=game)
    with pytest.raises(ValueError):
        table.submit(0, "use 19G Lounge DVD discard Blanket DVD")
    assert game.rooms[0].need() == expected
    table.submit(0, "use 19G Lounge DVD discard Blanket Pizza")
    assert game.rooms[0].placed == [played]
    assert game.waste[-2:] == [first, second]
    audit(game)


def test_listings_preview_next_recipe_without_opening_or_redrawing_it():
    from mental_rental.moving import CARDS, OPEN_DOOR_LISTINGS, audit, clean, place

    game = setup(301119, OPEN_DOOR_LISTINGS)
    fresh = game.stack[-1]
    for _ in range(3):
        needed = game.rooms[2].need()
        if needed not in game.hands[3]:
            game.deck.remove(needed)
            game.hands[3].append(needed)
        place(game, 3, 2, needed)
    stock = len(game.stack)
    view_before = view(game, 3)
    assert (
        not view_before.needs[2] and view_before.recipes[2][0] == CARDS[fresh]["First"]
    )
    assert game.rooms[2].dirty and game.rooms[2].card == fresh
    assert "MESS · next" in FiveTable(game=game).info(3)
    clean(game, 3, 2)
    assert not game.rooms[2].dirty and game.rooms[2].card == fresh
    assert len(game.stack) == stock
    audit(game)


def test_one_warning_evicts_at_the_second_shortfall():
    from mental_rental.moving import OPEN_DOOR_CHOICE_FLAT, OPEN_DOOR_WARNING

    for variant, limit in ((OPEN_DOOR_CHOICE_FLAT, 3), (OPEN_DOOR_WARNING, 2)):
        game = setup(301122, variant)
        assert view(game, 2).strike_limit == limit
        missed_once = inspect_rent(game, [0] * 4, [9] * 4)
        assert not missed_once.result and missed_once.strikes == 1
        missed_twice = inspect_rent(missed_once, [0] * 4, [9] * 4)
        assert missed_twice.strikes == 2
        assert missed_twice.result == ("Eviction" if limit == 2 else "")


def test_matching_ability_can_use_either_legal_finish_from_hand():
    from mental_rental.moving import OPEN_DOOR_CHOICE_FLAT, audit, place
    from mental_rental.moving_five import Move, options

    game = setup(301100, OPEN_DOOR_CHOICE_FLAT)
    assert "12E" in game.stack
    game.stack.remove("12E")
    game.stack.append(game.rooms[2].card)
    game.rooms[2].card = "12E"
    for name in ("Playing cards", "Pizza", "Projector", "Microphone"):
        if name not in game.hands[0]:
            game.deck.remove(name)
            game.hands[0].append(name)
    for name in ("Playing cards", "Pizza"):
        place(game, 0, 2, name)
    state = view(game, 0)
    assert state.needs[2] == "Projector"
    assert Move(2, "Microphone") in options(state, "10G")
    previous = next(cards for cards in [game.stack, *game.owns] if "10G" in cards)
    previous[previous.index("10G")] = game.owns[0][0]
    game.owns[0][0] = "10G"
    table = FiveTable(game=game)
    table.submit(0, "use 10G Garden Microphone")
    assert game.rooms[2].dirty and game.ip[0] == 1
    assert game.waste[-1] == "Microphone"
    audit(game)


def test_lean_draw_keeps_second_item_replacement_and_simplifies_the_first():
    from mental_rental.moving import (
        OPEN_DOOR_CHOICE_FLAT,
        OPEN_DOOR_LEAN_DRAW,
        audit,
        place,
    )

    for variant, difference in ((OPEN_DOOR_CHOICE_FLAT, 0), (OPEN_DOOR_LEAN_DRAW, 1)):
        game = setup(301122, variant)
        for slot in range(2):
            item = game.rooms[3].need()
            if item not in game.hands[0]:
                game.deck.remove(item)
                game.hands[0].append(item)
            held = len(game.hands[0])
            place(game, 0, 3, item)
            assert len(game.hands[0]) == held - (difference if slot == 0 else 0)
        assert game.cash[0] == 17  # $8 opening balance, $3 garage, $6 setup
        audit(game)


def test_learn_by_ear_honors_named_middle_item_destination():
    from mental_rental.moving import OPEN_DOOR_WARNING, audit, place

    game = setup(301100, OPEN_DOOR_WARNING)
    assert "9L" in game.stack
    game.stack[game.stack.index("9L")] = game.owns[0][0]
    game.owns[0][0] = "9L"
    for room in (0, 1):
        required = game.rooms[room].need()
        if required not in game.hands[0]:
            game.deck.remove(required)
            game.hands[0].append(required)
        place(game, 0, room, required)
    if "DVD" not in game.hands[0]:
        game.deck.remove("DVD")
        game.hands[0].append("DVD")
    table = FiveTable(game=game)
    with pytest.raises(ValueError):
        table.submit(0, "use 9L Garden")
    assert table.turn == 0 and "9L" not in game.seen
    table.submit(0, "use 9L Kitchen")
    assert len(game.rooms[0].placed) == 1
    assert game.rooms[1].placed[-1] == "DVD" and len(game.rooms[1].placed) == 2
    audit(game)


def test_host_can_use_alternate_final_item_instead_of_setup_cash():
    from mental_rental.moving import OPEN_DOOR_HOST, audit, place

    game = setup(301100, OPEN_DOOR_HOST)
    assert "12E" in game.stack
    game.stack.remove("12E")
    game.stack.append(game.rooms[2].card)
    game.rooms[2].card = "12E"
    for card in ("Playing cards", "Pizza", "Microphone"):
        if card not in game.hands[0]:
            game.deck.remove(card)
            game.hands[0].append(card)
    place(game, 0, 2, "Playing cards")
    game.deck.extend(["Projector"] * game.hands[0].count("Projector"))
    game.hands[0][:] = [card for card in game.hands[0] if card != "Projector"]
    cash = game.cash[0]
    table = FiveTable(game=game)
    table.submit(0, "play Garden both")
    assert game.ip[0] == 1 and game.cash[0] == cash
    assert game.waste[-3:] == ["Playing cards", "Pizza", "Microphone"]
    audit(game)


@pytest.mark.parametrize(
    "variant, finish",
    [
        ("moving-out-05.9-open-door-flex-setup", ("Popcorn", "Drinks")),
        ("moving-out-05.9-open-door-setup-only", ("Popcorn",)),
    ],
)
def test_flexible_setup_accepts_either_card_only_after_opening(variant, finish):
    from mental_rental.moving import audit, matching, place

    game = setup(301100, variant)
    game.rooms[2], game.rooms[3] = game.rooms[3], game.rooms[2]
    for item in ("DVD", "Speakers"):
        game.deck.remove(item)
        game.hands[0].append(item)
    assert matching(game, 2) == ("DVD",)
    with pytest.raises(ValueError):
        place(game, 0, 2, "Speakers")
    place(game, 0, 2, "DVD")
    assert matching(game, 2) == ("Projector", "Speakers")
    table = FiveTable(game=game)
    assert "Projector or Speakers" in table.info(0)
    table.submit(0, "play Garden Speakers")
    assert game.rooms[2].placed == ["DVD", "Speakers"]
    assert matching(game, 2) == finish
    assert game.cash[0] == 14
    audit(game)


def test_rental_reference_keeps_flexible_bathroom_setup_during_redraw():
    from mental_rental.moving import OPEN_DOOR_FLEX_SETUP, audit

    g = setup(301100, OPEN_DOOR_FLEX_SETUP)
    i = g.stack.index("6G")
    g.stack[i], g.owns[0][0] = g.owns[0][0], g.stack[i]
    i = g.stack.index("18G")
    g.stack[i], g.rooms[5].card = g.rooms[5].card, g.stack[i]
    for item in ("Projector", "Guitar"):
        g.deck.remove(item)
        g.hands[0].append(item)
    g.deck.extend(["Speakers"] * g.hands[0].count("Speakers"))
    g.hands[0][:] = [item for item in g.hands[0] if item != "Speakers"]
    table = FiveTable(game=g)
    table.submit(0, "use 6G Bathroom")
    assert g.rooms[5].placed == ["Projector", "Guitar"]
    assert g.cash[0] == 10
    audit(g)


def test_prepare_activity_leaves_the_finish_open_to_a_rival():
    from mental_rental.moving import OPEN_DOOR_PREP, audit, matching

    g = setup(301100, OPEN_DOOR_PREP)
    g.rooms[2], g.rooms[3] = g.rooms[3], g.rooms[2]
    table = FiveTable(game=g)
    for card in ("DVD", "Speakers"):
        g.deck.remove(card)
        g.hands[0].append(card)
    before = g.cash[0]
    table.submit(0, "play Garden setup")
    assert g.cash[0] == before + 6
    assert g.rooms[2].placed == ["DVD", "Speakers"]
    assert matching(g, 2) == ("Popcorn", "Drinks")
    assert g.ip == [0, 0, 0, 0]
    assert table.turn == 1
    audit(g)


def test_prepare_activity_checks_both_items_before_spending_either():
    from mental_rental.moving import OPEN_DOOR_PREP, matching, prepare_activity

    g = setup(301100, OPEN_DOOR_PREP)
    g.rooms[2], g.rooms[3] = g.rooms[3], g.rooms[2]
    for card in ("Projector", "Speakers"):
        while card in g.hands[0]:
            g.hands[0].remove(card)
            g.deck.append(card)
    g.deck.remove("DVD")
    g.hands[0].append("DVD")
    hand = g.hands[0].copy()
    with pytest.raises(ValueError):
        prepare_activity(g, 0, 2)
    assert matching(g, 2) == ("DVD",)
    assert g.hands[0] == hand
    assert g.cash[0] == 8


def test_any_order_spends_each_illustrated_item_once_and_pays_by_placement():
    from mental_rental.moving import OPEN_DOOR_ANY_ORDER, audit, matching, place

    g = setup(301100, OPEN_DOOR_ANY_ORDER)
    table = FiveTable(game=g)
    table.submit(0, "play Garden Fairy_lights")
    assert g.rooms[2].placed == ["Fairy lights"]
    assert matching(g, 2) == ("Blanket", "Guitar")
    g.deck.remove("Fairy lights")
    g.hands[0].append("Fairy lights")
    with pytest.raises(ValueError):
        place(g, 0, 2, "Fairy lights")
    place(g, 0, 2, "Blanket")
    assert g.cash[0] == 14
    assert matching(g, 2) == ("Guitar",)
    g.deck.remove("Guitar")
    g.hands[1].append("Guitar")
    place(g, 1, 2, "Guitar")
    assert g.titles["Garden"] == 1
    assert matching(g, 2) == ()
    audit(g)


def test_any_order_power_credits_only_the_item_it_can_replace():
    from mental_rental.moving import OPEN_DOOR_ANY_ORDER, audit, matching, view
    from mental_rental.moving_five import Move, execute, options

    g = setup(301100, OPEN_DOOR_ANY_ORDER)
    move = Move(2, "DVD", as_item="Guitar")
    assert move in options(view(g, 0), "9G")
    assert Move(2, "DVD", as_item="Blanket") not in options(view(g, 0), "9G")
    execute(g, 0, "9G", move, 1)
    assert g.rooms[2].placed == ["DVD"]
    assert matching(g, 2) == ("Blanket", "Fairy lights")
    audit(g)


def test_deposit_ranks_tied_titles_after_paying_the_last_bill():
    from mental_rental.moving import OPEN_DOOR_DEPOSIT, inspect_rent, room_score_track

    g = setup(301100, OPEN_DOOR_DEPOSIT)
    g.week = g.last_week
    g.cash = [24, 26, 10, 10]
    g.titles = {"Garden": 0, "Kitchen": 1}
    g.ip = [1, 1, 0, 0]
    g.record(0, "title", previous=None, room="Garden")
    g.record(1, "title", previous=None, room="Kitchen")
    assert room_score_track(g)[1] == (1, 0)
    assert inspect_rent(g, [8, 12, 8, 8], [8, 12, 8, 8]).result == "Mina"
    assert inspect_rent(g, [9, 11, 8, 8], [9, 11, 8, 8]).result == "Jules"
    assert inspect_rent(g, [9, 8, 10, 9], [9, 8, 10, 9]).result == "Jules"


def test_pay_a_housemate_without_a_placeholder_card_or_action():
    from mental_rental.moving import OPEN_DOOR_ANY_ORDER

    table = FiveTable(game=setup(301100, OPEN_DOOR_ANY_ORDER))
    hands = [hand.copy() for hand in table.game.hands]
    table.submit(1, "pay Kit 3")
    assert table.game.cash == [8, 5, 8, 11]
    assert table.game.hands == hands and table.turn == 0
    assert table.game.logs[-1]["event"] == "table_payment"
    assert "Jules paid Kit $3." in table.chat[-1]
    for command in ("pay Kit 6", "pay Jules 1", "pay Kit 0", "pay Kit -1"):
        with pytest.raises(ValueError):
            table.submit(1, command)
    table.paid[0] = 2
    with pytest.raises(ValueError):
        table.submit(1, "pay Kit 1")
    assert table.game.cash == [8, 5, 8, 11]


def test_two_items_finishes_on_any_second_distinct_requirement():
    from mental_rental.moving import OPEN_DOOR_TWO_ITEMS, audit, matching, place, view

    g = setup(301100, OPEN_DOOR_TWO_ITEMS)
    g.deck.remove("Guitar")
    g.hands[0].append("Guitar")
    place(g, 0, 2, "Guitar")
    assert matching(g, 2) == ("Blanket", "Fairy lights")
    assert view(g, 0).slots[2] == 2
    g.deck.remove("Guitar")
    g.hands[1].append("Guitar")
    with pytest.raises(ValueError):
        place(g, 1, 2, "Guitar")
    g.deck.remove("Fairy lights")
    g.hands[1].append("Fairy lights")
    place(g, 1, 2, "Fairy lights")
    assert g.titles == {"Garden": 1} and matching(g, 2) == ()
    assert g.cash[1] == 14 and g.rooms[2].dirty
    audit(g)


@pytest.mark.parametrize(
    "version, expected",
    [
        ("moving-out-05.9-open-door-two-items", 0),
        ("moving-out-05.9-open-door-one-move", -1),
    ],
)
def test_only_free_opening_version_adds_an_action_after_work(version, expected):
    g = setup(301100, version)
    table = FiveTable(game=g)
    table.submit(0, "work")
    assert table.bonus == expected


def test_inspection_reopens_only_as_many_rooms_as_the_deck_can_supply():
    from mental_rental.moving import OPEN_DOOR_TWO_ITEMS, audit, clean, reset_mess, view

    g = setup(301100, OPEN_DOOR_TWO_ITEMS)
    g.owns[0].extend(g.stack[:-1])
    del g.stack[:-1]
    for room in g.rooms[:2]:
        g.owns[0].append(room.card)
        room.card = ""
        room.dirty = True
    reset_mess(g)
    assert not g.rooms[0].dirty
    assert g.rooms[1].dirty and not g.stack
    assert view(g, 0).dirty == (1,)
    assert not view(g, 0).cleanable and not view(g, 0).activity_deck
    with pytest.raises(ValueError):
        clean(g, 0, 1)
    audit(g)


def test_door_charge_can_close_the_named_unstarted_room():
    from mental_rental.moving import OPEN_DOOR_ONE_MOVE_32, audit

    g = setup(301100, OPEN_DOOR_ONE_MOVE_32)
    g.stack.remove("18E")
    g.owns[0].append("18E")
    g.deck.remove("Speakers")
    g.hands[0].append("Speakers")
    table = FiveTable(game=g)
    table.submit(0, "use 18E in Laundry")
    assert g.dirty() == [4]
    assert table.turn == 1 and table.bonus == -1
    audit(g)


@pytest.mark.parametrize(
    "variant, fee",
    [
        ("moving-out-05.9-open-door-partner-act", 4),
        ("moving-out-05.9-open-door-partner-act-6", 6),
    ],
)
def test_partner_act_pays_for_opening_and_keeps_both_plays_in_one_room(variant, fee):
    from mental_rental.moving import audit, matching

    g = setup(301100, variant)
    g.stack.remove("20G")
    g.owns[0].append("20G")
    first, second, _ = matching(g, 2)
    for p, item in [(0, second), (1, first)]:
        if item not in g.hands[p]:
            g.deck.remove(item)
            g.hands[p].append(item)
    table = FiveTable(game=g)
    table.submit(0, "use 20G Jules Garden")
    assert g.cash == [8, 8, 8, 8]
    table.submit(1, "join")
    assert g.cash == [8 - fee, 8 + fee, 8, 8]
    with pytest.raises(ValueError):
        table.submit(1, "play Garage DVD")
    table.submit(1, f"play Garden {first.replace(' ', '_')}")
    with pytest.raises(ValueError):
        table.submit(0, "play Garage DVD")
    table.submit(0, f"play Garden {second.replace(' ', '_')}")
    assert table.turn == 1 and table.bonus == -1
    assert g.titles == {"Garden": 0}
    audit(g)


def test_room_perk_replaces_the_previous_title_holders_ability():
    from mental_rental.moving import OPEN_DOOR_ROOM_PERKS, audit, clean, matching, place

    g = setup(301100, OPEN_DOOR_ROOM_PERKS)
    starting = [cards[0] for cards in g.owns]
    for winner in (0, 1):
        if winner:
            clean(g, winner, 2)
        for item in matching(g, 2)[:2]:
            if item not in g.hands[winner]:
                g.deck.remove(item)
                g.hands[winner].append(item)
            place(g, winner, 2, item)
        if not winner:
            first_perk = g.room_perks["Garden"]
            g.seen.add(first_perk)
            g.private[2].add((winner, first_perk))
    assert g.titles == {"Garden": 1}
    assert g.owns[0] == [starting[0]]
    assert g.owns[1] == [starting[1], g.room_perks["Garden"]]
    assert g.retired == [first_perk]
    assert first_perk not in g.seen and not g.private[2]
    audit(g)


@pytest.mark.parametrize("response", ["give", "refuse"])
def test_sponsored_item_spends_the_turn_on_one_placement_or_one_draw(response):
    from mental_rental.moving import OPEN_DOOR_SPONSORED_ITEM, audit, matching

    g = setup(301100, OPEN_DOOR_SPONSORED_ITEM)
    g.stack.remove("20G")
    g.owns[0].append("20G")
    wanted = matching(g, 2)[0]
    if wanted not in g.hands[1]:
        g.deck.remove(wanted)
        g.hands[1].append(wanted)
    table = FiveTable(game=g)
    command = f"play Garden {wanted.replace(' ', '_')}"
    table.submit(0, f"use 20G Jules Garden {wanted.replace(' ', '_')}")
    before = g.hands[0].copy()
    table.submit(1, response)
    if response == "give":
        assert g.cash[1] == 12 and g.cash[0] == 8
        assert table.bonus == 0 and table.required
        with pytest.raises(ValueError):
            table.submit(0, "pass")
        table.submit(0, command)
        assert g.rooms[2].placed == [wanted]
    else:
        assert g.cash[1] == 8
        assert len(g.hands[0]) == len(before) + 1
        assert not g.rooms[2].placed
    assert table.turn == 1 and table.bonus == -1
    audit(g)


def test_clean_house_must_pay_final_inspection_even_with_zero_strikes():
    from mental_rental.moving import CLEAN_HOUSE, audit

    g = setup(301100, CLEAN_HOUSE)
    g.week = g.last_week
    g.strikes = 0
    g.titles = {"Lounge": 0}
    g.ip = [1, 0, 0, 0]
    for seat_idx in range(4):
        g.earn(seat_idx, 2)
    short = inspect_rent(g, [8, 8, 8, 7], [8, 8, 8, 8])
    assert short.result == "Eviction"
    paid = inspect_rent(g, [8, 8, 8, 8], [8, 8, 8, 8])
    assert paid.result == "Mina"
    audit(paid)


def test_clean_house_room_rewards_and_clean_draw():
    from mental_rental.moving import CLEAN_HOUSE, audit, matching, place

    g = setup(301100, CLEAN_HOUSE)
    garage_item = matching(g, 3)[0]
    if garage_item not in g.hands[0]:
        g.deck.remove(garage_item)
        g.hands[0].append(garage_item)
    place(g, 0, 3, garage_item)
    assert g.cash[0] == 12

    laundry_item = matching(g, 4)[0]
    if laundry_item not in g.hands[1]:
        g.deck.remove(laundry_item)
        g.hands[1].append(laundry_item)
    before_hand = len(g.hands[1])
    place(g, 1, 4, laundry_item)
    assert g.cash[1] == 10 and len(g.hands[1]) == before_hand + 1

    g.rooms[0].dirty = True
    table = FiveTable(game=g)
    hand_before = len(g.hands[0])
    table.submit(0, "clean Lounge")
    assert not g.rooms[0].dirty and len(g.hands[0]) == hand_before + 1
    audit(g)


def test_clean_house_weekly_exhaust_blocks_reuse_until_inspection():
    from mental_rental.moving import CLEAN_HOUSE, audit

    g = setup(301100, CLEAN_HOUSE)
    if "4E" in g.stack:
        g.stack.remove("4E")
        g.stack.append(g.owns[0][0])
        g.owns[0][0] = "4E"
    for _ in range(2 - g.hands[0].count("Pizza")):
        g.deck.remove("Pizza")
        g.hands[0].append("Pizza")
    table = FiveTable(game=g)
    before = len(g.hands[0])
    table.submit(0, "use 4E")
    assert g.cash[0] == 17 and len(g.hands[0]) == before and "4E" in g.exhausted
    for seat_idx in (1, 2, 3):
        table.submit(seat_idx, "work")
    with pytest.raises(ValueError):
        table.submit(0, "use 4E")
    table.submit(0, "work")
    for seat_idx in (1, 2, 3):
        table.submit(seat_idx, "work")
    for seat_idx in range(4):
        table.submit(seat_idx, "rent 8")
    assert not table.game.exhausted
    audit(table.game)


def test_clean_house_ability_cap_and_no_same_room_sweep():
    from mental_rental.moving import CLEAN_HOUSE, audit, matching

    g = setup(301100, CLEAN_HOUSE)
    if "6G" in g.stack:
        g.stack.remove("6G")
        g.owns[0].append("6G")
    g.owns[0].append(g.stack.pop())
    r0_item, r1_item = matching(g, 0)[0], matching(g, 1)[0]
    for needed in (r0_item, r1_item):
        if needed not in g.hands[0]:
            g.deck.remove(needed)
            g.hands[0].append(needed)
    table = FiveTable(game=g)
    table.submit(0, "use 6G Lounge")
    assert len(g.rooms[0].placed) == 1
    assert any(len(g.rooms[i].placed) == 1 for i in range(1, 6))
    while table.overflow == 0:
        table.submit(0, f"discard {g.hands[0][-1].replace(' ', '_')}")

    # Finishing a room while at 3 abilities prompts retirement down to 3.
    finish_item = matching(g, 0)[0]
    if finish_item not in g.hands[0]:
        g.deck.remove(finish_item)
        g.hands[0].append(finish_item)
    for seat_idx in (1, 2, 3):
        table.submit(seat_idx, "work")
    table.submit(0, f"play Lounge {finish_item.replace(' ', '_')}")
    assert table.retiring == 0 and len(g.owns[0]) == 4
    with pytest.raises(ValueError):
        table.submit(1, "work")
    drop = g.owns[0][0]
    table.submit(0, f"retire {drop}")
    assert table.retiring == -1 and len(g.owns[0]) == 3 and drop in g.retired
    audit(g)


def test_clean_house_deduplicated_abilities_and_full_bot_game():
    from mental_rental.moving import CLEAN_HOUSE, audit
    from mental_rental.moving_trial import play

    g = setup(301100, CLEAN_HOUSE)
    for key in ("6L", "18E"):
        if key in g.stack:
            g.stack.remove(key)
            g.owns[0].append(key)
    g.rooms[0].dirty = g.rooms[1].dirty = True
    if "Speakers" not in g.hands[0]:
        g.deck.remove("Speakers")
        g.hands[0].append("Speakers")
    table = FiveTable(game=g)
    table.submit(0, "use 18E")
    assert g.cash[0] == 20 and len(g.dirty()) == 2
    for seat_idx in (1, 2, 3):
        table.submit(seat_idx, "work")
    hand_before = len(g.hands[0])
    table.submit(0, "use 6L Lounge")
    assert not g.dirty() and len(g.hands[0]) == hand_before + 1
    audit(g)

    finished = play(301138, CLEAN_HOUSE)
    assert finished.result in ("Mina", "Jules", "Frankie", "Kit", "Eviction", "Timeout")
    assert all(len(cards) <= 3 for cards in finished.owns)
    audit(finished)
