"""Referee for the live four-player Tier 3 experiment. Commands replay from seed."""

from __future__ import annotations

from dataclasses import dataclass, field
from .moving import (
    Game,
    Room,
    NEIGHBORS,
    RESET,
    SETUP_PAY,
    OPEN_DOOR_LISTINGS,
    UNORDERED_ACTIVITY_VARIANTS,
    FOLLOW_UP_VARIANTS,
    alternate,
    matching,
    needed_item,
    remaining_items,
    placement_stage,
    salvage,
    NAMES,
    ROOMS,
    TIER3,
    CARDS,
    SLOTS,
    ITEMS,
    setup,
    check,
    audit,
    pay,
    clean,
    clean_shift,
    CLEAN_SHIFT_PAY,
    place,
    order,
    bill,
    inspect_rent,
    replace_plan,
    inspect_ability,
)


def display_recipe(g: Game, room: Room) -> tuple[str, ...]:
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        spent = tuple(
            actual if actual == required else f"{actual} as {required}"
            for actual, required in zip(room.placed, room.credited)
        )
        return (*spent, *remaining_items(room))
    recipe = [CARDS[room.card][slot] for slot in SLOTS]
    for i, primary in enumerate(recipe):
        other = alternate(g, room, i)
        if other:
            recipe[i] = f"{primary} or {other}"
    return tuple(recipe)


def seat(name: str) -> int:
    return NAMES.index(name.title())


def item(text: str) -> str:
    return next(x for x in ITEMS if x.lower() == text.lower().replace("_", " "))


def ability(k: str) -> str:
    return f"{k} {CARDS[k]['Ability']} — {CARDS[k]['Text']}"


@dataclass
class Table:
    game: Game = field(default_factory=lambda: setup(301100, TIER3))
    turn: int = 0
    chat: list[str] = field(default_factory=list)
    paid: dict[int, int] = field(default_factory=dict)
    promises: dict[int, int] = field(default_factory=dict)
    offers: dict[int, tuple[int, int, str, str]] = field(default_factory=dict)
    loans: list[tuple[int, str]] = field(default_factory=list)
    private: list[list[str]] = field(default_factory=lambda: [[] for _ in NAMES])

    def info(self, p: int) -> str:
        g = self.game
        if g.result:
            return "GAME OVER " + g.result + "\n" + "\n".join(self.chat[-12:])
        if self.turn < 8:
            active = order(g.opener)[self.turn % 4]
            status = "YOUR MOVE" if p == active else f"Waiting on {NAMES[active]}"
            if len(g.hands[active]) > 7 and active == p:
                status += " (discard after acting)"
        else:
            status = "RENT NOW" if p not in self.paid else "Rent locked"
        rows = [
            f"W{g.week} turn {self.turn + 1} {status}. Bill ${bill(g)} strikes {g.strikes}. IP "
            + str(dict(zip(NAMES, g.ip)))
        ]
        for i, r in enumerate(g.rooms):
            need = "MESS" if r.dirty else ""
            if not r.dirty or (r.card and g.variant == OPEN_DOOR_LISTINGS):
                joiner = " / " if g.variant in UNORDERED_ACTIVITY_VARIANTS else " > "
                preview = joiner.join(display_recipe(g, r)[len(r.placed) :])
                need = f"MESS · next {preview}" if r.dirty else preview
            rows.append(f"{ROOMS[i]} {len(r.placed) + 1}: {need}")
        rows += [
            "Discard " + str(sorted(set(g.waste))),
            f"You ${g.cash[p]} {g.hands[p]}",
        ]
        rows += [
            f"{NAMES[q]} {ability(k)}"
            for q in range(4)
            for k in g.owns[q]
            if q == p or k in g.seen or (q, k) in g.private[p]
        ]
        rows += [
            "Offers "
            + str(
                {
                    i: (NAMES[a], NAMES[b], x, y)
                    for i, (a, b, x, y) in self.offers.items()
                    if p in (a, b)
                }
            )
        ]
        rows.append("Paid uses remaining " + str([k for q, k in self.loans if p == q]))
        return "\n".join(rows + self.private[p][-2:] + self.chat[-10:])

    def transfer(self, p: int, q: int, x: str) -> None:
        g = self.game
        if x.isdigit():
            pay(g, p, q, int(x))
        elif x in CARDS:
            check(x in g.owns[p])
            self.loans.append((q, x))
        else:
            g.hands[p].remove(item(x))
            g.hands[q].append(item(x))

    def trade(self, p: int, a: list[str]) -> None:
        if a[0] == "offer":
            q = seat(a[1])
            check(p != q)
            i = len(self.chat) + 1
            self.offers[i] = (p, q, a[2], a[3])
            self.chat.append(
                f"{NAMES[p]} offers {a[2]} to {NAMES[q]} for {a[3]} [accept {i}]"
            )
        elif a[0] == "cancel":
            i = int(a[1])
            check(self.offers[i][0] == p)
            del self.offers[i]
        else:
            i = int(a[1])
            q, b, x, y = self.offers.pop(i)
            check(b == p)
            self.transfer(q, p, x)
            self.transfer(p, q, y)
            self.chat.append(f"{NAMES[p]} accepted #{i} from {NAMES[q]} ({x} for {y})")

    def settle_payment(self, p: int, args: list[str]) -> None:
        check(not self.paid and len(args) == 2)
        recipient, amount = seat(args[0]), int(args[1])
        check(amount > 0)
        pay(self.game, p, recipient, amount)
        self.game.record(p, "table_payment", recipient=recipient, amount=amount)
        self.chat.append(f"{NAMES[p]} paid {NAMES[recipient]} ${amount}.")

    def play(self, p: int, a: list[str]) -> None:
        g = self.game
        r = ROOMS.index(a[0].title())
        if g.variant in UNORDERED_ACTIVITY_VARIANTS:
            self.play_any_order(p, r, a[1:])
            return
        room = g.rooms[r]
        n = len(room.placed)
        s = needed_item(g, p, r)
        if len(a) > 1 and len(matching(g, r)) > 1:
            s = item(a[1])
            check(s in matching(g, r))
        check(s in g.hands[p])
        args = a[1:]
        if (
            n == 2
            or (n == 1 and g.variant in SETUP_PAY)
            or r in (0, 3)
            or (r == 4 and not n)
            or (r == 2 and n and g.variant != NEIGHBORS)
        ):
            place(g, p, r, s)
        elif r == 1:
            place(g, p, r, s, victim=seat(args[0]))
        else:
            g.hands[p].remove(s)
            room.placed.append(s)
            if r == 2 and g.waste and (not n or g.variant == NEIGHBORS):
                x = item(args[0])
                g.waste.remove(x)
                g.hands[p].append(x)
            if r == 4 and g.stack and g.open_rooms():
                replace_plan(g, ROOMS.index(args[0].title()))
            if r == 5:
                self.bath(p, n, args)
            g.draw(p)
            if g.variant in FOLLOW_UP_VARIANTS:
                g.record(
                    p,
                    "place",
                    item=s,
                    room=ROOMS[r],
                    slot=n + 1,
                    activity=CARDS[room.card]["Activity"],
                )
        self.chat.append(
            f"{NAMES[p]} placed {s} in {ROOMS[r]} #{n + 1}"
            + (" (+1 IP & ability)" if n == 2 else "")
        )

    def play_any_order(self, p: int, r: int, args: list[str]) -> None:
        g = self.game
        slot = placement_stage(g, g.rooms[r])
        placed_count = len(g.rooms[r].placed) + 1
        check(bool(args) or len(matching(g, r)) == 1)
        chosen = item(args[0]) if args else needed_item(g, p, r)
        extra = args[1:]
        victim, recovery, redraw = None, "", None
        if slot == 0 and r == 1:
            check(len(extra) <= 1)
            victim = seat(extra[0]) if extra else None
        elif slot == 0 and r == 2:
            check(len(extra) <= 1)
            recovery = item(extra[0]) if extra else ""
        elif slot == 0 and r == 5:
            redraw = tuple(item(name) for name in extra)
        else:
            check(not extra)
        place(g, p, r, chosen, victim=victim, recovery=recovery, redraw=redraw)
        self.chat.append(
            f"{NAMES[p]} placed {chosen} in {ROOMS[r]} #{placed_count}"
            + (" (activity claimed)" if slot == 2 else "")
        )

    def bath(self, p: int, n: int, args: list[str]) -> None:
        g = self.game
        if n:
            q = seat(args[0])
            if len(g.owns[q]) == 1:
                inspect_ability(g, p, q, g.owns[q][0])
            else:
                self.chat.append(
                    f"{NAMES[q]} please show {NAMES[p]} one ability privately"
                )
                self.show[q] = p
        else:
            check(len(args) <= 2)
            for x in args:
                g.discard(p, item(x))
            g.draw(p, len(args))

    show: dict[int, int] = field(default_factory=dict)
    overflow: int = -1

    def use(self, p: int, a: list[str]) -> None:
        g = self.game
        k = a[0]
        if k not in g.owns[p]:
            self.loans.remove((p, k))
        g.seen.add(k)
        self.chat.append(f"{NAMES[p]} used {CARDS[k]['Ability']}")
        if k in ("11E", "5E", "4E", "1G", "4G", "9G", "2G"):
            s = {
                "11E": "Drinks",
                "5E": "Blanket",
                "4E": "Pizza",
                "1G": "Popcorn",
                "4G": "Pizza",
                "9G": "DVD",
                "2G": "Microphone",
            }[k]
            g.discard(p, s)
            g.earn(p, {"11E": 10, "5E": 10, "4E": 11, "4G": 2}.get(k, 0))
            if k.endswith("G"):
                g.ip[p] += 2
            if k in ("11E", "5E", "9G", "2G"):
                g.draw(p)
            if k == "1G":
                self.private[p].append(str(g.deck[-2:]))
        elif k == "8G":
            q = seat(a[2])
            check(q != p)
            self.transfer(p, q, a[1])
            g.ip[p] += 2
            self.chat.append(f"{NAMES[q]} got an item from {NAMES[p]}")
        elif k == "11L":
            q = seat(a[2])
            check(q != p and item(a[1]) in ("Drinks", "Popcorn", "Pizza"))
            self.raid = (p, q, item(a[1]))
            self.chat.append(
                f"{NAMES[q]} must respond 'give' {a[1]} or 'refuse' to let {NAMES[p]} draw 2"
            )
        else:
            self.other(p, k, a[1:])

    raid: tuple[int, int, str] | None = None
    bonus: int = -1

    def other(self, p: int, k: str, args: list[str]) -> None:
        g = self.game
        if k in ("5G", "18G", "19L"):
            clean(g, p, ROOMS.index(args[0].title()))
            if k == "19L":
                q = seat(args[1])
                check(p != q)
                g.draw(p, 2)
                g.draw(q, 2)
            else:
                g.ip[p] += 2 if k == "5G" else 1
                g.earn(p, 4 if k == "18G" else 0)
        elif k == "11G":
            g.discard(p, "Popcorn")
            g.ip[p] += 1
            g.earn(p, 6)
        elif k == "15E":
            g.discard(p, "DVD")
            g.earn(p, 9)
            g.draw(p, 2)
        elif k == "6G":
            g.earn(p, -4)
            g.ip[p] += 2
            if not g.dirty():
                g.draw(p, 2)
        elif k == "1E":
            g.discard(p, "DVD")
            g.earn(p, 10)
            g.earn(seat(args[0]), 2)
        else:
            raise ValueError("Ask referee to enable " + k)

    def rent(self, p: int, n: int) -> None:
        g = self.game
        check(
            self.overflow < 0
            and self.turn == 8
            and p not in self.paid
            and 0 <= n <= g.cash[p]
        )
        self.paid[p] = n
        if len(self.paid) < 4:
            return
        paid = [self.paid[q] for q in range(4)]
        self.chat.append(f"W{g.week} rent ${bill(g)}. " + str(dict(zip(NAMES, paid))))
        self.game = inspect_rent(
            g, paid, [self.promises.get(q, paid[q]) for q in range(4)]
        )
        self.turn = 0
        self.offers.clear()
        self.promises.clear()
        self.paid.clear()

    def move(self, p: int, a: list[str]) -> None:
        g = self.game
        check(
            self.overflow < 0
            and self.turn < 8
            and p == order(g.opener)[self.turn % 4]
            and not self.raid
        )
        if self.bonus == p:
            check(a[0] in ("play", "pass"))
            self.bonus = -1
        elif a[0] == "pass":
            raise ValueError("No pending bonus")
        if a[0] == "play":
            self.play(p, a[1:])
        elif a[0] == "work":
            g.earn(p, 8)
            self.chat.append(NAMES[p] + " worked")
        elif a[0] == "clean":
            clean_shift(g, p, ROOMS.index(a[1].title()))
            reward = CLEAN_SHIFT_PAY.get(g.variant, 0)
            paid = f" and earned ${reward}" if reward else ""
            self.chat.append(NAMES[p] + " cleaned " + a[1] + paid)
            if g.variant == RESET:
                salvage(g, p)
        elif a[0] == "use":
            self.use(p, a[1:])
        elif a[0] == "search":
            needs = [s for r in range(len(g.rooms)) for s in matching(g, r)]
            check(bool(needs) and not set(needs).intersection(g.hands[p]))
            while g.deck or g.waste:
                g.draw(p)
                if g.hands[p][-1] in needs:
                    self.bonus = p
                    return
            g.earn(p, 8)
        else:
            check(a[0] == "pass")
        if not self.raid:
            self.turn += 1
            if len(g.hands[p]) > 7:
                self.overflow = p

    def submit(self, p: int, line: str) -> None:
        g = self.game
        check(not g.result)
        cmd, _, chat = line.partition("|")
        if chat.strip():
            self.chat.append(f"{NAMES[p]}: {chat.strip()}")
        for part in cmd.split(";"):
            a = part.strip().split()
            if not a:
                continue
            if a[0] in ("accept", "cancel", "offer"):
                check(not self.paid)
                self.trade(p, a)
            elif a[0] == "pay":
                self.settle_payment(p, a[1:])
            elif a[0] == "pledge":
                self.promises[p] = int(a[1])
                self.chat.append(f"{NAMES[p]} promises ${a[1]} rent")
            elif a[0] == "rent":
                self.rent(p, int(a[1]))
            elif a[0] == "discard":
                check(self.overflow == p and len(g.hands[p]) > 7)
                g.discard(p, item(a[1]))
                if len(g.hands[p]) <= 7:
                    self.overflow = -1
            elif a[0] == "show":
                inspect_ability(g, self.show.pop(p), p, a[1])
            elif a[0] in ("give", "refuse"):
                assert self.raid
                actor, q, x = self.raid
                check(q == p)
                if a[0] == "give":
                    self.transfer(p, actor, x)
                else:
                    g.draw(actor, 2)
                self.chat.append(f"{NAMES[p]} chose {a[0]}")
                self.raid = None
                self.bonus = actor
            else:
                self.move(p, a)
        if self.game.retired:
            self.expire_retired_deals()
        audit(self.game)

    def expire_retired_deals(self) -> None:
        retired = set(self.game.retired)
        expired = [(p, card) for p, card in self.loans if card in retired]
        self.loans = [(p, card) for p, card in self.loans if card not in retired]
        self.offers = {
            i: offer
            for i, offer in self.offers.items()
            if not retired.intersection(offer[2:])
        }
        self.chat.extend(
            f"{NAMES[p]}'s loan for {CARDS[card]['Ability']} expired."
            for p, card in expired
        )
