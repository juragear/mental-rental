"""Interactive referee table for Mental Rental 06.x Six Keys."""

from __future__ import annotations

from dataclasses import dataclass, field

from .moving import CARDS, ITEMS, NAMES, ROOMS, check
from .six_keys import (
    BUILD_PAY,
    CHOOSE_OPENER,
    COIN_VERSIONS,
    GARDEN_TOP,
    HAND_LIMIT,
    HIDDEN_COINS,
    LANDLORD_BONUS_KEY,
    MAX_RENT_BID,
    MAX_TRADE_COINS,
    STRIKE_LATE_FEE,
    PlaySpec,
    SixKeysGame,
    audit,
    double_build,
    garage_sale,
    inspect_rent,
    kitchen_swap,
    pay,
    rush_build,
    seat_order,
    setup,
    work,
)
from .six_keys_events import (
    active_card,
    active_key_cost,
    event_hand_limit,
    event_late_fee,
    event_trade_cap,
    keys_blocked,
)


def parse_seat(name: str) -> int:
    return NAMES.index(name.title())


def parse_room(name: str) -> int:
    return ROOMS.index(name.title())


def parse_item(text: str) -> str:
    clean = text.lower().replace("_", " ")
    return next(x for x in ITEMS if x.lower() == clean)


def _money(version: str, amount: int) -> str:
    if version in COIN_VERSIONS:
        return f"{amount}c"
    return f"${amount}"


def _parse_play(tokens: list[str]) -> PlaySpec:
    check(len(tokens) >= 1)
    card = parse_item(tokens[0])
    rest = tokens[1:]
    from_discard = "discard" in rest
    as_item = ""
    if "as" in rest:
        idx = rest.index("as")
        check(len(rest) > idx + 1)
        as_item = parse_item(rest[idx + 1])
    return card, from_discard, as_item


def _split_plays(tokens: list[str]) -> list[PlaySpec]:
    chunks: list[list[str]] = [[]]
    for tok in tokens:
        if tok == "+":
            chunks.append([])
        else:
            chunks[-1].append(tok)
    return [_parse_play(chunk) for chunk in chunks]


@dataclass
class SixKeysTable:
    game: SixKeysGame = field(default_factory=lambda: setup(600101))
    turn: int = 0
    chat: list[str] = field(default_factory=list)
    private: list[list[str]] = field(default_factory=lambda: [[] for _ in range(4)])
    paid: dict[int, int] = field(default_factory=dict)
    promises: dict[int, int] = field(default_factory=dict)
    offers: dict[int, tuple[int, int, str, str]] = field(default_factory=dict)
    rentals: list[tuple[int, str]] = field(default_factory=list)
    bathroom_peeked: bool = False
    overflow: int = -1
    opener_chooser: int = -1
    tape: list[tuple[int, str]] = field(default_factory=list)

    def week_turns(self) -> int:
        return self.game.players * self.game.turns_per_player()

    def active_seat(self) -> int:
        if self.turn >= self.week_turns():
            return -1
        return seat_order(self.game.opener, self.game.players)[
            self.turn % self.game.players
        ]

    def _status_text(self, p: int) -> str:
        if self.opener_chooser == p:
            return "CHOOSE NEXT OPENER (use: opener NAME)"
        if self.opener_chooser >= 0:
            return f"Waiting on {NAMES[self.opener_chooser]} to choose opener"
        if self.overflow == p:
            cap = event_hand_limit(self.game, HAND_LIMIT[self.game.version])
            return f"DISCARD DOWN TO {cap} (use: discard ITEM)"
        if self.turn < self.week_turns():
            act = self.active_seat()
            return "YOUR TURN" if act == p else f"Waiting on {NAMES[act]}"
        return "RENT NOW" if p not in self.paid else "Rent locked"

    def _room_lines(self) -> list[str]:
        g = self.game
        out = ["Rooms:"]
        for i, room in enumerate(g.rooms):
            rname = g.room_names[i]
            holder = NAMES[g.keys[rname]] if rname in g.keys else "Unclaimed"
            used = " [USED]" if rname in g.used_keys else ""
            if room.dirty:
                state = "MESS (locked until Rent Day)"
            else:
                placed = f"placed {room.placed}, " if room.placed else ""
                state = f"{CARDS[room.card]['Activity']} ({placed}needs {' / '.join(room.remaining())})"
            out.append(f"  - {rname} [{holder}{used}]: {state}")
        return out

    def _money_line(self, p: int) -> str:
        g = self.game
        pnames = NAMES[: g.players]
        label = "Public Coins" if g.version in COIN_VERSIONS else "Public Cash"
        if g.version in HIDDEN_COINS and g.active_event != "EV18":
            return f"YOUR COINS: {_money(g.version, g.cash[p])} (rivals hidden)"
        tag = " (Open Ledger!)" if g.active_event == "EV18" else ""
        return f"{label}{tag}: {dict(zip(pnames, g.cash))}"

    def info(self, p: int) -> str:
        g = self.game
        pnames = NAMES[: g.players]
        if g.result:
            return (
                f"GAME OVER: {g.result} | Final Keys {dict(zip(pnames, g.key_counts()))} | "
                f"Final Coins {dict(zip(pnames, g.cash))}\n"
                + "\n".join(self.chat[-15:])
            )
        final_tag = " [FINAL WEEK!]" if g.week == g.last_week else ""
        bill = _money(g.version, g.rent_bill())
        lines = [
            f"Week {g.week}/{g.last_week}{final_tag} · Turn {self.turn + 1}/{self.week_turns()} · {self._status_text(p)}",
            f"Rent {bill} · Strikes {g.strikes}/3 · Opener {NAMES[g.opener]}",
        ]
        ev = active_card(g)
        if ev is not None:
            lines.append(f"EVENT [{ev.code}] {ev.title}: {ev.text}")
        lines.append(
            f"{self._money_line(p)} | Key Counts: {dict(zip(pnames, g.key_counts()))}"
        )
        if g.exposed_seats:
            exp = [
                f"{NAMES[s]} ({_money(g.version, g.cash[s])}, hand={g.hands[s]})"
                for s in sorted(g.exposed_seats)
            ]
            lines.append("EXPOSED (Group Chat Blowup): " + "; ".join(exp))
        lines.extend(self._room_lines())
        if g.version in GARDEN_TOP:
            lines.append(
                f"Top 3 Discard (Garden Key): {g.garden_pool()} (total discard: {len(g.waste)})"
            )
        else:
            lines.append(f"Discard pile ({len(g.waste)}): {sorted(set(g.waste))}")
        lines.append(f"YOUR HAND ({len(g.hands[p])}): {g.hands[p]}")
        my_keys = [r for r, owner in g.keys.items() if owner == p]
        my_rents = [k for q, k in self.rentals if q == p]
        blk = " [BLACKOUT: powers off]" if keys_blocked(g) else ""
        lines.append(
            f"YOUR KEYS: {my_keys or 'None'}{blk} | RENTED KEYS: {my_rents or 'None'}"
        )
        if self.offers:
            visible = {
                oid: f"{NAMES[a]} gives {x} to {NAMES[b]} for {y}"
                for oid, (a, b, x, y) in self.offers.items()
                if p in (a, b)
            }
            if visible:
                lines.append(f"OPEN OFFERS: {visible}")
        if self.private[p]:
            lines.append("PRIVATE NOTES: " + " | ".join(self.private[p][-3:]))
        if self.chat:
            lines.append(
                "RECENT TABLE TALK:\n" + "\n".join("  " + c for c in self.chat[-12:])
            )
        return "\n".join(lines)

    def _rented_for(self, p: int) -> set[str]:
        return {k for q, k in self.rentals if q == p}

    def _consume_rental(self, p: int, key_name: str) -> None:
        if self.game.keys.get(key_name) != p and (p, key_name) in self.rentals:
            self.rentals.remove((p, key_name))

    def _transfer(self, sender: int, recipient: int, token: str) -> None:
        g = self.game
        if token.isdigit():
            pay(g, sender, recipient, int(token))
        elif token.title() in ROOMS:
            key = token.title()
            check(g.keys.get(key) == sender and key not in g.used_keys)
            self.rentals.append((recipient, key))
        else:
            card = parse_item(token)
            check(card in g.hands[sender])
            g.hands[sender].remove(card)
            g.hands[recipient].append(card)

    def _trade(self, p: int, args: list[str]) -> None:
        check(not self.paid or self.game.active_event == "EV16")
        if args[0] == "offer":
            check(len(args) == 4)
            q = parse_seat(args[1])
            check(p != q)
            base_cap = MAX_TRADE_COINS.get(self.game.version)
            cap = event_trade_cap(self.game, base_cap) if base_cap is not None else None
            if cap is not None:
                x_coin, y_coin = args[2].isdigit(), args[3].isdigit()
                check(not (x_coin and y_coin))
                if x_coin:
                    check(1 <= int(args[2]) <= cap)
                if y_coin:
                    check(1 <= int(args[3]) <= cap)
            oid = len(self.tape) + len(self.offers) + 1
            self.offers[oid] = (p, q, args[2], args[3])
            self.chat.append(
                f"[Offer #{oid}] {NAMES[p]} offers {args[2]} to {NAMES[q]} for {args[3]}"
            )
        elif args[0] == "cancel":
            oid = int(args[1])
            check(self.offers[oid][0] == p)
            del self.offers[oid]
            self.chat.append(f"{NAMES[p]} cancelled Offer #{oid}.")
        else:
            oid = int(args[1])
            a, b, x, y = self.offers.pop(oid)
            check(b == p)
            self._transfer(a, b, x)
            self._transfer(b, a, y)
            self.chat.append(
                f"{NAMES[p]} accepted Offer #{oid} ({NAMES[a]}'s {x} for {y})."
            )

    def _do_build(self, p: int, args: list[str]) -> None:
        check(len(args) >= 2)
        rname = args[0].title()
        check(rname in self.game.room_names)
        room_idx = self.game.room_names.index(rname)
        plays = _split_plays(args[1:])
        rented = self._rented_for(p)
        before_dirty = self.game.rooms[room_idx].dirty
        before_step = len(self.game.rooms[room_idx].placed)
        payout = BUILD_PAY[self.game.version][before_step + len(plays) - 1]
        self.game = rush_build(self.game, p, room_idx, plays, rented=rented)
        if any(spec[1] for spec in plays):
            self._consume_rental(p, "Garden")
        if any(spec[2] and spec[2] != spec[0] for spec in plays):
            self._consume_rental(p, "Laundry")
        finished = not before_dirty and self.game.rooms[room_idx].dirty
        parts = [
            f"{c}"
            + (f" (as {a})" if a and a != c else "")
            + (" from discard" if d else "")
            for c, d, a in plays
        ]
        paid_str = f" (+{_money(self.game.version, payout)})" if payout else ""
        extra = f" -> FINISHED {rname}! Seized {rname} Key!" if finished else ""
        verb = "rushed" if len(plays) == 2 else "built"
        self.chat.append(
            f"{NAMES[p]} {verb} {' + '.join(parts)} in {rname}{paid_str}.{extra}"
        )

    def _do_rent(self, p: int, amount: int) -> None:
        max_bid = MAX_RENT_BID.get(self.game.version, self.game.cash[p])
        check(
            self.overflow < 0
            and self.turn == self.week_turns()
            and p not in self.paid
            and 0 <= amount <= min(self.game.cash[p], max_bid)
        )
        self.paid[p] = amount
        if len(self.paid) < self.game.players:
            return
        seats = self.game.seats()
        paid_list = [self.paid[q] for q in seats]
        pledges = [self.promises.get(q, paid_list[q]) for q in seats]
        total = sum(paid_list)
        w, v = self.game.week, self.game.version
        bill = self.game.rent_bill()
        fee = event_late_fee(self.game, STRIKE_LATE_FEE.get(v, 0))
        wipe_n = self.game.wipe_messes()
        self.game = inspect_rent(self.game, paid_list, pledges)
        summary = ", ".join(f"{NAMES[q]} {_money(v, paid_list[q])}" for q in seats)
        self.chat.append(
            f"=== W{w} RENT REVEAL: {summary} (Total {_money(v, total)} / {_money(v, bill)}) ==="
        )
        if any(
            e["week"] == w and e["event"] == "late_fee" for e in self.game.logs[-6:]
        ):
            self.chat.append(
                f"LANDLORD LATE FEE! Every player pays {_money(v, fee)} (min 0)!"
            )
        for e in self.game.logs[-6:]:
            if e["week"] == w and e["event"] == "event_rent":
                notes = e["notes"]
                assert isinstance(notes, list)
                for note in notes:
                    self.chat.append(f"EVENT: {note}")
        if any(
            e["week"] == w and e["event"] == "house_wipe" for e in self.game.logs[-6:]
        ):
            self.chat.append(
                f"LANDLORD HOUSE WIPE! {wipe_n}+ messes reset all {len(self.game.room_names)} rooms!"
            )
        if any(e["week"] == w and e["event"] == "notice" for e in self.game.logs[-10:]):
            self.chat.append(
                f"MOVE-OUT NOTICE! Week {self.game.last_week} is the FINAL WEEK!"
            )
        self._log_rent_outcome(v, bill, total, paid_list)
        if not self.game.result:
            nxt_ev = active_card(self.game)
            if nxt_ev is not None:
                self.chat.append(
                    f"=== WEEK {self.game.week} EVENT [{nxt_ev.code}] {nxt_ev.title}: {nxt_ev.text} ==="
                )
        self.turn = 0
        self.paid.clear()
        self.promises.clear()
        self.offers.clear()
        self.rentals.clear()
        self.bathroom_peeked = False

    def _log_rent_outcome(
        self, v: str, bill: int, total: int, paid_list: list[int]
    ) -> None:
        if self.game.result:
            top_bid = max(paid_list)
            if (
                v in LANDLORD_BONUS_KEY
                and total >= bill
                and top_bid > 0
                and paid_list.count(top_bid) == 1
            ):
                top_p = paid_list.index(top_bid)
                self.chat.append(
                    f"LANDLORD'S BONUS KEY! {NAMES[top_p]} paid the most and earned +1 Bonus Key!"
                )
            self.chat.append(f"*** RESULT: {self.game.result} ***")
        elif self.game.version in CHOOSE_OPENER:
            self.opener_chooser = self.game.opener
            self.chat.append(
                f"{NAMES[self.opener_chooser]} paid the most and chooses Week {self.game.week} opener! (Strikes: {self.game.strikes}/3)"
            )
        else:
            self.chat.append(
                f"Next week opener: {NAMES[self.game.opener]} (Strikes: {self.game.strikes}/3)"
            )

    def _do_peek(self, p: int, rival_name: str) -> None:
        check(
            self.turn == self.week_turns()
            and p not in self.paid
            and not self.bathroom_peeked
        )
        rented = self._rented_for(p)
        check(not keys_blocked(self.game))
        check(self.game.keys.get("Bathroom") == p or "Bathroom" in rented)
        check("Bathroom" not in self.game.used_keys)
        q = parse_seat(rival_name)
        check(q != p and q in self.paid)
        cost = active_key_cost(self.game)
        if cost:
            check(self.game.cash[p] >= cost)
            self.game.earn(p, -cost)
        self.game.used_keys.add("Bathroom")
        self._consume_rental(p, "Bathroom")
        self.bathroom_peeked = True
        amt = _money(self.game.version, self.paid[q])
        self.private[p].append(
            f"W{self.game.week} Bathroom peek: {NAMES[q]} locked {amt}"
        )
        self.chat.append(
            f"{NAMES[p]} used Bathroom Key to privately peek at {NAMES[q]}'s rent bid!"
        )

    def _check_overflow(self, p: int) -> None:
        cap = event_hand_limit(self.game, HAND_LIMIT.get(self.game.version))
        if cap is not None and len(self.game.hands[p]) > cap:
            self.overflow = p

    def _do_discard(self, p: int, card_name: str) -> None:
        cap = event_hand_limit(self.game, HAND_LIMIT.get(self.game.version))
        check(cap is not None and self.overflow == p)
        assert cap is not None
        card = parse_item(card_name)
        self.game.discard(p, card)
        if len(self.game.hands[p]) <= cap:
            self.overflow = -1
        self.chat.append(f"{NAMES[p]} discarded {card} (hand limit {cap}).")

    def _do_sale(self, p: int, card_name: str) -> None:
        check(
            self.opener_chooser < 0
            and self.overflow < 0
            and self.turn < self.week_turns()
            and p == self.active_seat()
        )
        card = parse_item(card_name)
        self.game = garage_sale(self.game, p, card)
        self.chat.append(f"{NAMES[p]} held a Garage Sale: discarded {card} for +2c!")

    def _do_double(self, p: int, args: list[str]) -> None:
        check("&" in args)
        split = args.index("&")
        left, right = args[:split], args[split + 1 :]
        check(len(left) >= 2 and len(right) >= 2)
        r1 = self.game.room_names.index(left[0].title())
        r2 = self.game.room_names.index(right[0].title())
        s1, s2 = _parse_play(left[1:]), _parse_play(right[1:])
        self.game = double_build(
            self.game, p, r1, s1, r2, s2, rented=self._rented_for(p)
        )
        self.chat.append(
            f"{NAMES[p]} Double-Booked {left[0].title()} ({s1[0]}) and {right[0].title()} ({s2[0]})!"
        )

    def _do_kitchen(self, p: int, rival_name: str, item_name: str) -> None:
        check(
            self.opener_chooser < 0
            and self.overflow < 0
            and self.turn < self.week_turns()
            and p == self.active_seat()
        )
        q, give = parse_seat(rival_name), parse_item(item_name)
        self.game, got = kitchen_swap(self.game, p, q, give, rented=self._rented_for(p))
        self._consume_rental(p, "Kitchen")
        self.private[p].append(f"Kitchen swap with {NAMES[q]}: gave {give}, got {got}")
        self.private[q].append(
            f"{NAMES[p]} Kitchen-swapped you: took {got}, gave {give}"
        )
        self.chat.append(
            f"{NAMES[p]} used Kitchen Key to swap an item with {NAMES[q]}!"
        )

    def _do_opener(self, p: int, target_name: str) -> None:
        check(self.opener_chooser == p)
        q = parse_seat(target_name)
        self.game.opener = q
        self.opener_chooser = -1
        self.chat.append(
            f"{NAMES[p]} chose {NAMES[q]} to go first in Week {self.game.week}!"
        )

    def _do_pledge(self, p: int, amt: int) -> None:
        check(self.game.active_event != "EV17")
        cap = (
            max(self.game.cash[p], self.game.rent_bill())
            if self.game.version in HIDDEN_COINS
            else self.game.cash[p]
        )
        check(0 <= amt <= cap)
        self.promises[p] = amt
        self.chat.append(
            f"{NAMES[p]} pledges {_money(self.game.version, amt)} for rent."
        )

    def _do_work(self, p: int) -> None:
        check(
            self.opener_chooser < 0
            and self.overflow < 0
            and self.turn < self.week_turns()
            and p == self.active_seat()
        )
        rented = self._rented_for(p)
        before = self.game.cash[p]
        self.game = work(self.game, p, rented=rented)
        self._consume_rental(p, "Garage")
        self._consume_rental(p, "Lounge")
        gain = _money(self.game.version, self.game.cash[p] - before)
        self.chat.append(f"{NAMES[p]} worked (+{gain}).")
        self.turn += 1
        self._check_overflow(p)

    def _run_cmd(self, p: int, args: list[str]) -> None:
        verb = args[0].lower()
        if verb == "opener":
            check(len(args) == 2)
            self._do_opener(p, args[1])
        elif verb == "discard":
            check(len(args) == 2)
            self._do_discard(p, args[1])
        elif verb in ("offer", "accept", "cancel"):
            self._trade(p, args)
        elif verb == "pay":
            check(
                not self.paid
                and len(args) == 3
                and self.game.version not in MAX_TRADE_COINS
            )
            q, amt = parse_seat(args[1]), int(args[2])
            check(amt > 0)
            pay(self.game, p, q, amt)
            self.chat.append(
                f"{NAMES[p]} paid {NAMES[q]} {_money(self.game.version, amt)}."
            )
        elif verb == "pledge":
            self._do_pledge(p, int(args[1]))
        elif verb == "kitchen":
            check(self.opener_chooser < 0 and len(args) == 3)
            self._do_kitchen(p, args[1], args[2])
        elif verb == "sale":
            check(len(args) == 2)
            self._do_sale(p, args[1])
        elif verb == "double":
            check(
                self.opener_chooser < 0
                and self.overflow < 0
                and self.turn < self.week_turns()
                and p == self.active_seat()
            )
            self._do_double(p, args[1:])
            self.turn += 1
            self._check_overflow(p)
        elif verb == "work":
            self._do_work(p)
        elif verb == "build":
            check(
                self.opener_chooser < 0
                and self.overflow < 0
                and self.turn < self.week_turns()
                and p == self.active_seat()
            )
            self._do_build(p, args[1:])
            self.turn += 1
            self._check_overflow(p)
        elif verb == "peek":
            check(len(args) == 2)
            self._do_peek(p, args[1])
        elif verb == "rent":
            check(len(args) == 2)
            self._do_rent(p, int(args[1]))
        else:
            raise ValueError(f"Unknown command: {verb}")

    def submit(self, p: int, line: str) -> None:
        check(not self.game.result)
        cmd, _, talk = line.partition("|")
        for part in cmd.split(";"):
            tokens = part.strip().split()
            if tokens:
                self._run_cmd(p, tokens)
        if talk.strip():
            self.chat.append(f"{NAMES[p]}: {talk.strip()}")
        self.tape.append((p, line))
        audit(self.game)
