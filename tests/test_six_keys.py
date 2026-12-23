"""Tests for Mental Rental 06.x Six Keys (06.0, 06.1, 06.2)."""

import asyncio
from pathlib import Path
import pytest

from mental_rental.moving import ROOMS
from mental_rental.six_keys import (
    VERSION,
    VERSION_061,
    VERSION_062,
    VERSION_063,
    VERSION_064,
    VERSION_065,
    VERSION_066,
    VERSION_067,
    audit,
    build,
    double_build,
    garage_sale,
    inspect_rent,
    kitchen_swap,
    rush_build,
    setup,
    simulate,
    work,
)
from mental_rental.six_keys_batch import play_async_game, rotate_personas
from mental_rental.six_keys_events import EVENT_CARDS
from mental_rental.six_keys_live import SixKeysTable
from mental_rental.six_keys_telemetry import aggregate_batch


def test_work_and_garage_lounge_keys_061():
    g = setup(600101, version=VERSION_061)
    g1 = work(g, 0)
    assert g1.cash[0] == 13 and len(g1.hands[0]) == 7
    audit(g1)

    g1.keys["Garage"] = 0
    g1.keys["Lounge"] = 0
    g2 = work(g1, 0)
    assert g2.cash[0] == 22 and len(g2.hands[0]) == 10
    audit(g2)


def test_build_pays_to_prep_and_crowns_on_third_item_061():
    g = setup(600101, version=VERSION_061)
    needs = list(g.rooms[0].remaining())
    expected_cash = (15, 24, 24)
    for idx, item in enumerate(needs):
        if item not in g.hands[0]:
            g.deck.remove(item)
            g.hands[0].append(item)
        g = build(g, 0, 0, item)
        assert g.cash[0] == expected_cash[idx]
        if idx < 2:
            assert not g.rooms[0].dirty and "Lounge" not in g.keys
        else:
            assert g.rooms[0].dirty and g.keys["Lounge"] == 0
    with pytest.raises(ValueError):
        build(g, 1, 0, needs[0])
    audit(g)


def test_garden_laundry_and_kitchen_keys_061():
    g = setup(600101, version=VERSION_061)
    g.keys["Garden"] = 0
    g.keys["Laundry"] = 0
    g.keys["Kitchen"] = 0
    need0, need1, _ = g.rooms[2].remaining()
    g.deck.remove(need0)
    g.waste.append(need0)
    g = build(g, 0, 2, need0, from_discard=True)
    assert g.rooms[2].placed == [need0]

    spare = next(x for x in g.hands[0] if x != need1)
    g = build(g, 0, 2, spare, as_item=need1)
    assert "Laundry" in g.used_keys and len(g.rooms[2].placed) == 2
    with pytest.raises(ValueError):
        build(g, 0, 1, g.hands[0][0], as_item=g.rooms[1].remaining()[0])

    before_len = len(g.hands[0])
    g, got = kitchen_swap(g, 0, 1, g.hands[0][0])
    assert (
        "Kitchen" in g.used_keys and got in g.hands[0] and len(g.hands[0]) == before_len
    )
    audit(g)


def test_three_messes_wipe_all_six_rooms_and_three_keys_trigger_notice():
    g = setup(600101, version=VERSION_061)
    for r in range(3):
        for item in list(g.rooms[r].remaining()):
            if item not in g.hands[0]:
                g.deck.remove(item)
                g.hands[0].append(item)
            g = build(g, 0, r, item)
    partial = g.rooms[3].remaining()[0]
    if partial not in g.hands[1]:
        g.deck.remove(partial)
        g.hands[1].append(partial)
    g = build(g, 1, 3, partial)
    assert len(g.rooms[3].placed) == 1 and len(g.dirty_rooms()) == 3

    for p in range(4):
        g.earn(p, 8)
    after = inspect_rent(g, [8, 8, 8, 8], [8, 8, 8, 8])
    assert after.last_week == 2
    assert all(not r.dirty and not r.placed for r in after.rooms)
    assert any(e["event"] == "house_wipe" for e in after.logs)
    audit(after)


def test_final_week_shortfall_evicts_even_at_zero_strikes():
    g = setup(600101, version=VERSION_061)
    g.week = g.last_week
    g.keys["Lounge"] = 0
    for p in range(4):
        g.earn(p, 4)
    evicted = inspect_rent(g, [8, 8, 8, 7], [8, 8, 8, 8])
    assert evicted.result == "Eviction"
    survived = inspect_rent(g, [8, 8, 8, 8], [8, 8, 8, 8])
    assert survived.result == "Mina"
    audit(survived)


def test_live_table_rental_bathroom_peek_and_cash_tiebreak_061():
    t = SixKeysTable(game=setup(600101, version=VERSION_061))
    t.game.keys["Bathroom"] = 1
    t.game.keys["Garage"] = 2
    t.submit(2, "offer Jules Garage 3 | Rent Garage for $3?")
    oid = next(iter(t.offers))
    t.submit(1, f"accept {oid} | Deal!")
    assert t.game.cash[1] == 5 and t.game.cash[2] == 11
    for _ in range(2):
        for p in (1, 2, 3, 0):
            t.submit(p, "work")
            while t.overflow == p:
                t.submit(p, f"discard {t.game.hands[p][-1].replace(' ', '_')}")
    assert t.turn == 8 and len(t.game.waste) >= 4
    t.submit(0, "rent 8")
    t.submit(2, "rent 10")
    t.submit(3, "rent 8")
    t.submit(1, "peek Frankie | Let me check Frankie's bid.")
    assert "Frankie locked $10" in t.info(1)
    assert "Frankie locked $10" not in t.info(0)
    t.submit(1, "rent 11")
    assert t.game.week == 2 and t.game.opener == 1
    assert not t.game.used_keys and not t.rentals
    audit(t.game)


def test_062_coins_rush_build_and_top3_garden_key():
    g = setup(600303, version=VERSION_062)
    assert g.cash == [3, 3, 3, 3]
    g = work(g, 0)
    assert g.cash[0] == 4
    g.keys["Garage"] = 0
    g = work(g, 0)
    assert g.cash[0] == 6

    n0, n1, n2 = g.rooms[0].remaining()
    for need in (n0, n1, n2):
        if need not in g.hands[0]:
            g.deck.remove(need)
            g.hands[0].append(need)
    # Rush 0 -> 2 pays only slot 2 (+3 Coins), not 2+3!
    g = rush_build(g, 0, 0, [(n0, False, ""), (n1, False, "")])
    assert g.cash[0] == 9 and len(g.rooms[0].placed) == 2
    # Reject 3-item rush in a single turn.
    r1 = g.rooms[1].remaining()
    with pytest.raises(ValueError):
        rush_build(g, 0, 1, [(x, False, "") for x in r1])

    # Garden Key in 06.2 is 1/wk and only sees top 3 of discard pile.
    g.keys["Garden"] = 1
    target = g.rooms[1].remaining()[0]
    g.deck.remove(target)
    g.waste.append(target)
    for _ in range(3):
        filler = next(x for x in g.deck if x != target)
        g.deck.remove(filler)
        g.waste.append(filler)
    with pytest.raises(ValueError):
        build(g, 1, 1, target, from_discard=True)
    # Move target into top 3 and build cleanly, marking Garden used.
    g.waste.remove(target)
    g.waste.append(target)
    g = build(g, 1, 1, target, from_discard=True)
    assert "Garden" in g.used_keys
    with pytest.raises(ValueError):
        build(g, 1, 2, g.rooms[2].remaining()[0], from_discard=True)
    audit(g)


def test_062_final_rent_highest_bid_tiebreak_and_live_rush():
    g = setup(600303, version=VERSION_065)
    assert len(g.stack) + len(g.rooms) == 20
    assert len(g.deck) + sum(len(h) for h in g.hands) == 60
    g.week = g.last_week
    g.keys["Kitchen"] = 0
    g.keys["Garden"] = 1
    g.earn(0, 7)  # Mina has 10c
    g.earn(1, 5)  # Jules has 8c
    # Jules bids MORE on Final Rent (6c vs Mina's 4c) and wins even though Mina kept more coins!
    ended = inspect_rent(g, [4, 6, 0, 0], [4, 6, 0, 0])
    assert ended.result == "Jules"
    audit(ended)
    # Exact tie on Keys, Final Rent Bid, and Coins Left shares the lease cleanly.
    g.earn(1, 2)  # Both Mina and Jules have 10c
    tied = inspect_rent(g, [5, 5, 0, 0], [5, 5, 0, 0])
    assert tied.result == "Mina & Jules"
    audit(tied)

    t = SixKeysTable(game=setup(600303, version=VERSION_065))
    p = t.active_seat()
    n0, n1, n2 = t.game.rooms[3].remaining()
    for need in (n0, n1, n2):
        if need not in t.game.hands[p]:
            t.game.deck.remove(need)
            t.game.hands[p].append(need)
    t.submit(p, f"build Garage {n0.replace(' ', '_')}")
    q = t.active_seat()
    for need in (n1, n2):
        if need not in t.game.hands[q]:
            t.game.deck.remove(need)
            t.game.hands[q].append(need)
    t.submit(
        q,
        f"build Garage {n1.replace(' ', '_')} + {n2.replace(' ', '_')} | Sniped in one turn!",
    )
    assert t.game.keys["Garage"] == q and t.game.rooms[3].dirty
    audit(t.game)


def test_063_strike_late_fee_and_fair_market_trade_cap():
    g = setup(600404, version=VERSION_063)
    assert g.cash == [3, 3, 3, 3]
    after = inspect_rent(g, [1, 1, 0, 0], [2, 2, 2, 2])
    # Strike 1 deducts a 2-Coin Late Fee (min 0) in 06.3!
    assert after.strikes == 1 and after.cash == [0, 0, 1, 1]
    audit(after)

    # 06.4: 3-Coin Late Fee makes "everyone dials 0" cost 12c (> 10c rent)!
    g4 = setup(600404, version=VERSION_065)
    for seat in range(4):
        g4.earn(seat, 1)
    all_zero = inspect_rent(g4, [0, 0, 0, 0], [0, 0, 0, 0])
    assert all_zero.strikes == 1 and all_zero.cash == [1, 1, 1, 1]
    assert sum(g4.cash) - sum(all_zero.cash) == 12
    audit(all_zero)

    # 06.4: hidden coins in live view + top payer chooses next opener!
    t = SixKeysTable(game=setup(600404, version=VERSION_065))
    assert "YOUR COINS: 3c (rivals hidden)" in t.info(0)
    assert "Public Coins" not in t.info(0)
    # Valid 2-Coin card trade succeeds; 3+ Coin kingmaking dump and free pay are rejected!
    t.submit(0, "offer Jules 2 Pizza")
    with pytest.raises(ValueError):
        t.submit(0, "offer Jules 3 Pizza")
    with pytest.raises(ValueError):
        t.submit(0, "pay Jules 1")
    t.turn = 8
    t.submit(0, "rent 3")
    t.submit(1, "rent 3")
    t.submit(2, "rent 2")
    t.submit(3, "rent 2")
    assert t.opener_chooser == 1  # Jules wins tiebreak clockwise after Mina (0)
    with pytest.raises(ValueError):
        t.submit(1, "work")  # Must choose opener first!
    t.submit(1, "opener Kit")
    assert t.opener_chooser == -1 and t.game.opener == 3
    audit(t.game)


def test_063_two_and_three_player_scaling():
    # 3-player: 5 rooms (no Garden), 8c Rent, 2 turns/player, 2+ Mess House Wipe.
    g3 = setup(600505, version=VERSION_065, players=3)
    assert g3.room_names == ("Lounge", "Kitchen", "Garage", "Laundry", "Bathroom")
    assert g3.rent_bill() == 8 and g3.turns_per_player() == 2 and g3.wipe_messes() == 2
    assert len(g3.hands) == 3 and g3.cash == [3, 3, 3]
    g3.rooms[0].dirty = g3.rooms[1].dirty = True
    after3 = inspect_rent(g3, [3, 3, 2], [3, 3, 2])
    assert any(e["event"] == "house_wipe" for e in after3.logs)
    audit(after3)

    # 2-player: 4 rooms (no Garden/Bathroom), 7c Rent, 3 turns/player, 2+ Mess Wipe.
    g2 = setup(600606, version=VERSION_065, players=2)
    assert g2.room_names == ("Lounge", "Kitchen", "Garage", "Laundry")
    assert g2.rent_bill() == 7 and g2.turns_per_player() == 3 and g2.wipe_messes() == 2
    assert len(g2.hands) == 2 and g2.cash == [3, 3]
    # Final Rent shortfall in 2P awards win to higher payer (prevents spite-eviction); tie = Eviction.
    g2.week = g2.last_week
    g2.keys["Lounge"] = 0
    g2.earn(0, 1)  # Mina has 4c (more than half of 7c!), Jules has 3c
    no_spite = inspect_rent(g2, [4, 0], [4, 3])
    assert no_spite.result == "Mina"
    audit(no_spite)
    tied_evict = inspect_rent(g2, [2, 2], [2, 2])
    assert tied_evict.result == "Eviction"
    audit(tied_evict)

    # Reject unsupported player counts and non-4P on legacy versions.
    with pytest.raises(ValueError):
        setup(1, version=VERSION_065, players=1)
    with pytest.raises(ValueError):
        setup(1, version=VERSION_065, players=5)
    with pytest.raises(ValueError):
        setup(1, version=VERSION_062, players=3)


def test_065_landlord_bonus_key_build_payout_and_unified_shortfall():
    # 06.5 flips Build payout to +3c (1st card), +2c (2nd card), 0c + Key (3rd card),
    # while preserving 06.4's +2c / +3c / 0c.
    g4 = setup(600701, version=VERSION_064)
    n0, n1, n2 = g4.rooms[0].remaining()
    for need in (n0, n1, n2):
        if need not in g4.hands[0]:
            g4.deck.remove(need)
            g4.hands[0].append(need)
    g4 = build(g4, 0, 0, n0)
    assert g4.cash[0] == 5  # 3 + 2 in 06.4
    g4 = build(g4, 0, 0, n1)
    assert g4.cash[0] == 8  # 5 + 3 in 06.4

    g5 = setup(600701, version=VERSION_065)
    for need in (n0, n1, n2):
        if need not in g5.hands[0]:
            g5.deck.remove(need)
            g5.hands[0].append(need)
    g5 = build(g5, 0, 0, n0)
    assert g5.cash[0] == 6  # 3 + 3 in 06.5
    g5 = build(g5, 0, 0, n1)
    assert g5.cash[0] == 8  # 6 + 2 in 06.5
    g5 = build(g5, 0, 0, n2)
    assert g5.cash[0] == 8 and g5.keys["Lounge"] == 0
    audit(g5)

    # Landlord's Bonus Key: sole highest Final Rent payer earns +1 Bonus Key if Rent clears!
    # Ties after Bonus Key break by Most Coins Left (no double-dip with Biggest Bid!).
    # Mina leads 2 Keys (3c), Jules has 1 Key (6c), Frankie has 1 Key (4c), Kit 0 Keys (3c).
    # Jules bids 5c (sole highest, keeps 1c left!), Mina bids 3c (0c left) -> Jules ties at 2 Keys and wins on Coins Left (1c > 0c)!
    g = setup(600702, version=VERSION_065)
    g.week = g.last_week
    g.keys["Lounge"] = 0
    g.keys["Kitchen"] = 0
    g.keys["Garage"] = 1
    g.keys["Laundry"] = 2
    g.earn(1, 3)  # Jules 6c
    g.earn(2, 1)  # Frankie 4c
    bonus_win = inspect_rent(g, [3, 5, 2, 0], [3, 5, 2, 0])
    assert bonus_win.result == "Jules"
    audit(bonus_win)
    # If Jules goes all-in at 6c (0c left) while Mina holds 1c back (2c bid, 1c left), Mina wins on Coins Left!
    holdback_win = inspect_rent(g, [2, 6, 2, 0], [2, 6, 2, 0])
    assert holdback_win.result == "Mina"
    audit(holdback_win)

    # Tied highest Final Rent bid awards NO Bonus Key -> Mina's 2 Keys still win!
    g.earn(2, 1)  # Frankie 5c
    tied_top = inspect_rent(g, [2, 5, 5, 0], [2, 5, 5, 0])
    assert tied_top.result == "Mina"
    audit(tied_top)

    # Unified Final Rent shortfall (4P/3P/2P): sole highest payer wins; tie = Eviction!
    anti_spite = inspect_rent(g, [3, 0, 0, 0], [3, 0, 0, 0])
    assert anti_spite.result == "Mina"
    audit(anti_spite)
    tied_short = inspect_rent(g, [3, 3, 0, 0], [3, 3, 0, 0])
    assert tied_short.result == "Eviction"
    audit(tied_short)
    all_zero_short = inspect_rent(g, [0, 0, 0, 0], [0, 0, 0, 0])
    assert all_zero_short.result == "Eviction"
    audit(all_zero_short)


def test_066_event_deck_and_key_events():
    assert len(EVENT_CARDS) == 24
    assert len({e.code for e in EVENT_CARDS}) == 24
    g = setup(600801, version=VERSION_066)
    assert g.active_event != "" and len(g.event_deck) == 5
    audit(g)

    # EV03 Garage Sale: discard 1 item for +2c once per week.
    g.active_event = "EV03"
    g.sale_used.clear()
    before_c = g.cash[0]
    g = garage_sale(g, 0, g.hands[0][0])
    assert g.cash[0] == before_c + 2
    with pytest.raises(ValueError):
        garage_sale(g, 0, g.hands[0][0])
    audit(g)

    # EV06 DIY Weekend: 1 free wild without Laundry Key.
    g.active_event = "EV06"
    g.diy_used.clear()
    need = g.rooms[0].remaining()[0]
    spare = next(x for x in g.hands[0] if x != need)
    g = build(g, 0, 0, spare, as_item=need)
    assert 0 in g.diy_used and len(g.rooms[0].placed) == 1
    audit(g)

    # EV20 Short Lease: 2nd card on 1-card room finishes immediately for 0c + Key.
    g.active_event = "EV20"
    need2 = g.rooms[0].remaining()[0]
    if need2 not in g.hands[1]:
        g.deck.remove(need2)
        g.hands[1].append(need2)
    cash_before = g.cash[1]
    g = build(g, 1, 0, need2)
    assert g.rooms[0].dirty and g.keys["Lounge"] == 1 and g.cash[1] == cash_before
    audit(g)

    # EV21 Blackout: disables Key powers (Garage, Kitchen) and gives +1c Work.
    g.active_event = "EV21"
    g.keys["Garage"] = 2
    g.keys["Kitchen"] = 2
    c2 = g.cash[2]
    g = work(g, 2)
    assert g.cash[2] == c2 + 2  # base 1c + Blackout 1c (Garage +2c disabled!)
    with pytest.raises(ValueError):
        kitchen_swap(g, 2, 0, g.hands[2][0])
    audit(g)

    # EV08 Double Booking: 1 card onto two different open rooms in one turn.
    g.active_event = "EV08"
    i1, i2 = g.rooms[1].remaining()[0], g.rooms[2].remaining()[0]
    for item in (i1, i2):
        if item not in g.hands[3]:
            g.deck.remove(item)
            g.hands[3].append(item)
    c3 = g.cash[3]
    g = double_build(g, 3, 1, (i1, False, ""), 2, (i2, False, ""))
    assert (
        g.cash[3] == c3 + 6
        and len(g.rooms[1].placed) == 1
        and len(g.rooms[2].placed) == 1
    )
    audit(g)

    # EV17 Quiet Hours blocks pledges in SixKeysTable.
    t = SixKeysTable(game=setup(600802, version=VERSION_066))
    t.game.active_event = "EV17"
    with pytest.raises(ValueError):
        t.submit(0, "pledge 3")

    # EV19 Deadbeat Notice strips a Key from lowest payer before final scoring.
    g_dead = setup(600803, version=VERSION_066)
    g_dead.active_event = "EV19"
    g_dead.week = g_dead.last_week
    g_dead.keys["Lounge"] = 0
    g_dead.keys["Kitchen"] = 1
    for seat in range(4):
        g_dead.earn(seat, 3)
    res = inspect_rent(g_dead, [1, 4, 3, 2], [1, 4, 3, 2])
    assert "Lounge" not in res.keys and res.result == "Jules"
    audit(res)


def test_066_async_batch_harness_and_telemetry(tmp_path: Path):
    personas0 = rotate_personas(0)
    personas1 = rotate_personas(1)
    assert personas0[0].key != personas1[0].key

    async def fake_ask(
        seat: int, phase: str, prompt: str, schema: dict[str, object]
    ) -> dict[str, object]:
        if phase in ("turn", "turn_retry"):
            marker = "LEGAL MAIN ACTIONS: "
            idx = prompt.find(marker)
            opts = [
                x.strip()
                for x in prompt[idx + len(marker) :].splitlines()[0].split(",")
            ]
            pick = opts[-1] if len(opts) > 1 else "work"
            return {"free_cmd": "", "main_cmd": pick, "talk": "Making moves."}
        if phase == "peek":
            return {
                "peek_target": "Mina" if seat != 0 else "Jules",
                "talk": "Checking!",
            }
        if phase == "rent":
            return {
                "pledge": 3,
                "rent": 3,
                "next_opener": "Mina",
                "talk": "Fair share.",
            }
        return {
            "fun": 9,
            "strategy": 9,
            "negotiation": 8,
            "bluffing": 9,
            "room_variety": 8,
            "abilities": 9,
            "pacing": 9,
            "comeback": 8,
            "endgame": 9,
            "ease_of_upkeep": 8,
            "event_deck": 9,
            "best_event": "EV06",
            "problem_event": "EV13",
            "balance_note": "Tight race.",
            "physical_friction": "Need Rent Bid cards for 0c bluffs.",
        }

    async def run_two() -> str:
        runs = await asyncio.gather(
            play_async_game(600901, fake_ask, game_index=0),
            play_async_game(600902, fake_ask, game_index=1),
        )
        for r in runs:
            audit(r.table.game)
        return aggregate_batch(list(runs), tmp_path / "batch")

    md = asyncio.run(run_two())
    assert "2-Game Agent Batch Report" in md
    assert (tmp_path / "batch" / "games.csv").exists()
    assert (tmp_path / "batch" / "events_impact.csv").exists()
    assert (tmp_path / "batch" / "ratings.csv").exists()


def test_067_balance_tunings_rent_cap_and_seat4_equalizer():
    # Seat 4 in Week 1 starts with +1 Coin (4c instead of 3c) in 06.7 4P.
    g = setup(600950, version=VERSION_067)
    last_seat = (g.opener + 3) % 4
    ev01_bonus = 1 if g.active_event == "EV01" else 0
    ev24_bonus = 2 if last_seat in g.exposed_seats else 0
    assert g.cash[last_seat] == 4 + ev01_bonus + ev24_bonus
    assert g.cash[g.opener] == 3 + ev01_bonus
    audit(g)

    # Max single Rent bid is capped at 10c in 06.7 (matches physical 0-10 Rent Bid cards).
    g.event_deck = []
    g.earn(0, 12)
    with pytest.raises(ValueError):
        inspect_rent(g, [11, 0, 0, 0], [11, 0, 0, 0])

    # EV14 Power Bill is +2c total (12c in 4P) in 06.7 vs +4c (14c) in 06.6.
    g.active_event = "EV14"
    assert g.rent_bill() == 12
    g66 = setup(600950, version=VERSION_066)
    g66.active_event = "EV14"
    assert g66.rent_bill() == 14

    # EV12 Split the Bills in 06.7: 0 Keys -> +2c, 2+ Keys -> -1c (visible state!).
    g.active_event = "EV12"
    g.keys = {"Lounge": 0, "Kitchen": 0}
    c0, c1 = g.cash[0], g.cash[1]
    res12 = inspect_rent(g, [5, 2, 2, 1], [5, 2, 2, 1])
    assert res12.cash[0] == c0 - 5 - 1  # paid 5c rent + 1c leader tax
    assert res12.cash[1] == c1 - 2 + 2  # paid 2c rent + 2c underdog aid
    audit(res12)

    # EV19 Deadbeat Notice in 06.7 skips key strip when Rent falls short!
    g.active_event = "EV19"
    g.keys = {"Lounge": 0}
    short19 = inspect_rent(g, [0, 0, 0, 0], [0, 0, 0, 0])
    assert "Lounge" in short19.keys and short19.strikes == 1
    audit(short19)

    # EV15 House Chores in 06.7 discards 1 card on 0 finishes instead of adding a Strike!
    g.active_event = "EV15"
    g.finished_rooms_week.clear()
    res15 = inspect_rent(g, [4, 2, 2, 2], [4, 2, 2, 2])
    assert res15.strikes == 0
    audit(res15)


def test_068_blackout_surcharge_power_bill_and_deadbeat_transfer():
    g = setup(600960, version=VERSION)
    g.event_deck = []
    # EV21 Blackout in 06.8: Garage passive still works (+1 base +1 Garage +1 Blackout = +3c),
    # and active Kitchen swap works for 1c surcharge (and fails at 0c)!
    g.active_event = "EV21"
    g.keys["Garage"] = 0
    g.keys["Kitchen"] = 0
    c0 = g.cash[0]
    g = work(g, 0)
    assert g.cash[0] == c0 + 3
    g, _ = kitchen_swap(g, 0, 1, g.hands[0][0])
    assert g.cash[0] == c0 + 2
    audit(g)

    # EV14 Power Bill in 06.8: +2c Rent and top payer(s) draw 2 Item cards.
    g.active_event = "EV14"
    g.earn(0, 6)
    g.earn(1, 6)
    h0 = len(g.hands[0])
    res14 = inspect_rent(g, [6, 3, 2, 1], [6, 3, 2, 1])
    assert len(res14.hands[0]) == h0 + 2
    audit(res14)

    # EV19 Deadbeat Notice in 06.8: when Rent clears, lowest payer transfers 2c to highest payer (no Key lost!).
    g2 = setup(600961, version=VERSION)
    g2.event_deck = []
    g2.active_event = "EV19"
    g2.keys["Lounge"] = 2
    for s in range(4):
        g2.earn(s, 4)
    c0_b, c2_b = g2.cash[0], g2.cash[2]
    res19 = inspect_rent(g2, [5, 3, 0, 2], [5, 3, 0, 2])
    assert "Lounge" in res19.keys
    assert res19.cash[0] == c0_b - 5 + 2
    assert res19.cash[2] == c2_b - 0 - 2
    audit(res19)

    # Laundry/DIY Wild in 06.8 works on a 1-card build only (rejected in a 2-card Rush!).
    g3 = setup(600962, version=VERSION)
    g3.active_event = ""
    g3.keys["Laundry"] = 0
    n0, n1, _ = g3.rooms[0].remaining()
    if n0 not in g3.hands[0]:
        g3.deck.remove(n0)
        g3.hands[0].append(n0)
    spare = next(x for x in g3.hands[0] if x != n1)
    with pytest.raises(ValueError):
        rush_build(g3, 0, 0, [(n0, False, ""), (spare, False, n1)])
    g3_ok = build(g3, 0, 0, spare, as_item=n1)
    assert "Laundry" in g3_ok.used_keys
    audit(g3_ok)


def test_bot_simulation_completes_cleanly():
    for version in (
        VERSION_061,
        VERSION_062,
        VERSION_065,
        VERSION_066,
        VERSION_067,
        VERSION,
    ):
        for seed in range(600100, 600112):
            g = simulate(seed, version=version)
            valid = {"Mina", "Jules", "Frankie", "Kit", "Eviction", "Timeout"}
            assert all(part in valid for part in g.result.split(" & "))
            assert len(ROOMS) == 6
            audit(g)
    for players in (2, 3):
        for seed in range(600200, 600210):
            g = simulate(seed, version=VERSION, players=players)
            valid = {"Mina", "Jules", "Frankie", "Eviction", "Timeout"}
            assert all(part in valid for part in g.result.split(" & "))
            audit(g)
