"""Interactive seats for the five-activity trial."""

from __future__ import annotations
from dataclasses import dataclass, field
from .moving import (
    CARDS,
    ACTIVITY_NAMES,
    FIVE,
    PUBLIC_CASH,
    REHEARSAL,
    CARD_REVISIONS,
    TITLE_STACK,
    RENT_CREDIT_VARIANTS,
    TITLE_VARIANTS,
    ROOM_TITLE_VARIANTS,
    ROOM_HOSTS_POWERS,
    PARTNER_ACT_VARIANTS,
    OPEN_DOOR_SPONSORED_ITEM,
    CLEAN_HOUSE,
    WEEKLY_EXHAUST_VARIANTS,
    ABILITY_CAP,
    build_payment,
    retire_ability,
    FREE_OPENER_VARIANTS,
    UNORDERED_ACTIVITY_VARIANTS,
    followup_allowed,
    title_stack,
    room_score_track,
    CHOICE_FINISH,
    FOLLOW_UP_VARIANTS,
    GARAGE_SALE_PAY,
    host_activity,
    prepare_activity,
    matching,
    sell,
    NOTICE_VARIANTS,
    SETUP_PAY,
    NAMES,
    ROOMS,
    Game,
    setup,
    view,
    check,
    order,
)
from .moving_live import Table, seat, item
from .moving_five import (
    DECK,
    TEXT,
    REVISED_TEXT,
    ENSEMBLE_TEXT,
    PARTNER_ACT_TEXT,
    SPONSORED_ITEM_TEXT,
    PARTNER_GIFT_TEXT,
    SOCIAL_POWER_TEXT,
    CLEAN_HOUSE_TEXT,
    execute,
    options,
    value,
    reworked,
)
from .moving_effects import activate
from .moving_policy import destinations, legal


@dataclass
class FiveTable(Table):
    game: Game = field(default_factory=lambda: setup(301100, FIVE))
    guest: int = -1
    host: int = -1
    only: str = ""
    where: int = -1
    drafting: int = -1
    pack: tuple[str, ...] = ()
    extra_start: int = -1
    opening_bonus: bool = False
    prize: tuple[int, int, str, str, int, bool] | None = None
    request: tuple[int, int, str, str] | None = None
    retiring: int = -1
    exclude_room: int = -1

    def _card_texts(self) -> dict[str, str]:
        text = {**TEXT, **REVISED_TEXT} if self.game.variant == REHEARSAL else TEXT
        if self.game.variant in CARD_REVISIONS:
            text = {**TEXT, **ENSEMBLE_TEXT}
        if self.game.variant in TITLE_STACK:
            text = {**text, "13L": PARTNER_GIFT_TEXT}
        if self.game.variant == ROOM_HOSTS_POWERS:
            text = {**text, **SOCIAL_POWER_TEXT}
        if self.game.variant in PARTNER_ACT_VARIANTS:
            amount = build_payment(self.game.variant)
            text = {**text, "20G": PARTNER_ACT_TEXT.replace("$4", f"${amount}")}
        if self.game.variant == OPEN_DOOR_SPONSORED_ITEM:
            text = {**text, "20G": SPONSORED_ITEM_TEXT}
        if self.game.variant == CLEAN_HOUSE:
            text = {**text, **CLEAN_HOUSE_TEXT}
        if self.game.variant in GARAGE_SALE_PAY:
            pay_amt = GARAGE_SALE_PAY[self.game.variant]
            text = {**text, "19E": f"Discard any two hand items for ${pay_amt}."}
        return text

    def info(self, p: int) -> str:
        out = super().info(p).replace(" IP {", " completions {", 1)
        for k, s in self._card_texts().items():
            out = out.replace(CARDS[k]["Text"], s)
        if self.game.exhausted:
            lines = [
                f"{line} (exhausted)"
                if any(f" {k} " in line for k in self.game.exhausted)
                else line
                for line in out.splitlines()
            ]
            out = "\n".join(lines)
        if self.game.variant in PUBLIC_CASH:
            balances = dict(zip(NAMES, self.game.cash))
            out = f"Public cash {balances}\n" + out
        if self.game.variant in RENT_CREDIT_VARIANTS:
            out = f"Shared rent credit ${self.game.rent_credit}\n" + out
        if self.game.variant in TITLE_VARIANTS:
            out = out.replace(" completions {", " titles {", 1)
            out += self.activity_titles()
        if (
            self.game.variant in NOTICE_VARIANTS
            and self.game.week == self.game.last_week
            and not self.game.result
        ):
            out = "FINAL WEEK. This inspection decides the winner.\n" + out
        if p == self.drafting:
            out += "\nPack Light preview " + str(dict(enumerate(self.pack, 1)))
        if p == self.retiring:
            out += "\nRetire one ability down to 3 (retire CARD)"
        if self.game.notes[p]:
            out += "\nYour private peeks " + ", ".join(self.game.notes[p][-3:])
        return out

    def activity_titles(self) -> str:
        titles = {
            ACTIVITY_NAMES.get(key, key): NAMES[p]
            for key, p in self.game.titles.items()
        }
        table = {
            ROOMS[r]: CARDS[room.card]["Activity"]
            for r, room in enumerate(self.game.rooms)
            if room.card
        }
        details = f"\nRoom activities {table}\nCurrent activity titles {titles}"
        if self.game.variant in ROOM_TITLE_VARIANTS:
            grouped = [
                f"{score} [{' > '.join(NAMES[seat] for seat in holders)}]"
                for score, holders in reversed(
                    list(enumerate(room_score_track(self.game)))
                )
                if holders
            ]
            details += "\nScore track (top first within each score) " + " · ".join(
                grouped
            )
        elif self.game.variant in TITLE_STACK:
            stack = title_stack(self.game.logs)
            names = [
                NAMES[p]
                for p in sorted(range(len(stack)), key=stack.__getitem__, reverse=True)
            ]
            details += "\nFinal tie priority " + ", ".join(names)
        return details

    def play(self, p: int, a: list[str]) -> None:
        r = ROOMS.index(a[0].title())
        if a[1:] == ["both"]:
            check(self.bonus < 0)
            host_activity(self.game, p, r)
            self.chat.append(f"{NAMES[p]} finished {ROOMS[r]} with both items.")
            return
        if len(a) > 1 and a[1] == "setup":
            check(self.bonus < 0 and len(a) <= (3 if r == 1 else 2))
            victim = seat(a[2]) if len(a) == 3 else None
            prepare_activity(self.game, p, r, victim)
            self.chat.append(f"{NAMES[p]} opened and set up {ROOMS[r]}.")
            return
        check(
            (not self.opening_bonus or not self.game.rooms[r].placed)
            and self.where in (-1, r)
            and r != self.exclude_room
            and (not self.only or self.only in matching(self.game, r))
        )
        if self.only and self.game.variant in UNORDERED_ACTIVITY_VARIANTS:
            check(len(a) == 1 or item(a[1]) == self.only)
        super().play(p, a)
        self.chat[-1] = self.chat[-1].replace("+1 IP & ability", "activity claimed")
        if self.game.variant == CLEAN_HOUSE and self.guest >= 0:
            self.exclude_room = r
        self._check_retire(p)

    def _check_retire(self, p: int) -> None:
        cap = ABILITY_CAP.get(self.game.variant)
        if cap is not None and len(self.game.owns[p]) > cap:
            self.retiring = p

    def _mark_used(self, k: str) -> None:
        if self.game.variant in WEEKLY_EXHAUST_VARIANTS:
            self.game.exhausted.add(k)

    def use(self, p: int, a: list[str]) -> None:
        g = self.game
        k = a[0]
        check(k in DECK)
        if g.variant in WEEKLY_EXHAUST_VARIANTS:
            check(k not in g.exhausted)
        if k not in TEXT and k in ("11E", "5E", "4E", "11L", "19L", "15E", "1E"):
            if g.variant == CLEAN_HOUSE and k == "4E":
                self.use_legacy(p, a, next(i for i, h in enumerate(g.owns) if k in h))
                return
            super().use(p, a)
            self._mark_used(k)
            return
        owner = next(i for i, h in enumerate(g.owns) if k in h)
        if owner != p:
            self.loans.remove((p, k))
        if k == "14L" and len(a) == 5 and a[1] == "offer":
            self.offer_prize(p, a[2], a[3], a[4], 2, True)
            self._mark_used(k)
            return
        if k == "4L" and len(a) == 5 and a[1] == "offer":
            self.offer_prize(p, a[2], a[2], a[3], int(a[4]), False)
            self._mark_used(k)
            return
        if k in ("12L", "17L") and len(a) == 4 and a[1] == "ask":
            self.ask_player(p, k, item(a[2]), seat(a[3]))
            self._mark_used(k)
            return
        if k == "5L" and g.variant in SETUP_PAY:
            self.drafting, self.pack = p, tuple(g.clone().raw(5))
            g.seen.add(k)
            self._mark_used(k)
            self.chat.append(
                f"{NAMES[p]} uses Pack Light and privately inspects the deck."
            )
            return
        if k == "1L" and len(a) > 1:
            self.copy_ability(p, owner, a[1:], a[1])
            return
        if k == "10L":
            q = seat(a[1])
            check(q != p)
            g.seen.add(k)
            self._mark_used(k)
            self.bonus, self.guest = q, p
            self.duet = True
            self.chat.append(
                f"{NAMES[p]} invited {NAMES[q]} to Duet. Play first or pass."
            )
            return
        if not reworked(view(g, p), k):
            self.use_legacy(p, a, owner)
            return
        self.resolve_card(p, a)

    def use_legacy(self, p: int, a: list[str], owner: int) -> None:
        g, k = self.game, a[0]
        player = view(g, p)
        check(legal(player, k))
        recipient = seat(a[2]) if k == "7E" and len(a) == 3 and a[1] == "to" else None
        discarded = None
        if k == "19E" and len(a) == 4 and a[1] == "discard":
            discarded = item(a[2]), item(a[3])
        elif g.variant == CHOICE_FINISH and k == "19E":
            check(len(a) == 3)
            discarded = item(a[1]), item(a[2])
        room = None
        if k == "9L" and len(a) > 1:
            check(len(a) == 2)
            room = ROOMS.index(a[1].title())
        elif k in ("6E", "18E") and len(a) > 1 and a[1] == "in":
            check(len(a) == 3)
            room = ROOMS.index(a[2].title())
        check(room is None or room in destinations(player, k))
        g.seen.add(k)
        activate(g, p, k, owner, recipient=recipient, discarded=discarded, room=room)
        self.chat.append(f"{NAMES[p]} used {DECK[k]['Ability']}")
        if recipient is not None:
            self.chat.append(f"{NAMES[recipient]} drew an item from Sponsored Post.")

    def copy_ability(self, p: int, owner: int, a: list[str], copy: str) -> None:
        g, k = self.game, "1L"
        check(
            copy in DECK
            and copy[-1] in "EG"
            and copy in g.seen
            and copy not in g.owns[p]
            and copy not in g.exhausted
        )
        if reworked(view(g, p), copy):
            self.resolve_card(p, a, exhaust=False)
        else:
            discarded = None
            if copy == "19E" and len(a) == 3:
                discarded = item(a[1]), item(a[2])
            activate(g, p, k, owner, copied=copy, discarded=discarded)
        g.seen.add(k)
        self._mark_used(k)
        self.chat.append(f"{NAMES[p]} copied with Piracy")

    def _parse_card_mods(
        self, a: list[str], k: str, any_order: bool
    ) -> tuple[list[str], str, tuple[str, ...] | None, tuple[str, ...] | None]:
        redraw = downsizing_cost = None
        as_item = ""
        if "as" in a:
            i = a.index("as")
            check(any_order and len(a) == i + 2)
            as_item, a = item(a[-1]), a[:i]
        if "redraw" in a:
            i = a.index("redraw")
            check(k == "4G")
            redraw, a = tuple(item(s) for s in a[i + 1 :]), a[:i]
        if "discard" in a:
            i = a.index("discard")
            check(k == "19G" and len(a[i + 1 :]) == 2)
            downsizing_cost, a = tuple(item(s) for s in a[i + 1 :]), a[:i]
        return a, as_item, redraw, downsizing_cost

    def resolve_card(self, p: int, a: list[str], *, exhaust: bool = True) -> None:
        g, k = self.game, a[0]
        v = view(g, p)
        a, as_item, redraw, downsizing_cost = self._parse_card_mods(a, k, v.any_order)
        opts = [m for m in options(v, k) if not as_item or m.as_item == as_item]
        q = order(p + 1)[0]
        for arg in a[1:]:
            if arg.title() in NAMES:
                q = seat(arg)
            elif arg.title() in ROOMS:
                r = ROOMS.index(arg.title())
                opts = [m for m in opts if r in (m.room, m.other)]
            else:
                opts = [m for m in opts if m.item == item(arg)]
        check(bool(opts))
        m = max(opts, key=lambda x: value(v, k, x))
        if k == "20G":
            if exhaust:
                self._mark_used(k)
            if v.sponsored_item:
                self.ask_player(p, k, m.item, q)
                self.where = m.room
                return
            self.invite_player(p, q, m.room)
            return
        execute(g, p, k, m, q, redraw=redraw, downsizing_cost=downsizing_cost)
        g.seen.add(k)
        if exhaust:
            self._mark_used(k)
        self._check_retire(p)
        substitution = (
            f" ({m.item} as {m.as_item})" if m.as_item and m.item != m.as_item else ""
        )
        self.chat.append(f"{NAMES[p]} used {DECK[k]['Ability']}{substitution}")
        if k in ("8G", "11G") or (k == "5G" and g.variant != REHEARSAL):
            self.bonus = p
            if k == "8G":
                self.guest = q
                self.chat.append(
                    f"{NAMES[q]} gets an item and may play after {NAMES[p]}"
                )
            if k == "5G":
                self.where = m.room
            if k == "11G":
                self.only = m.item

    def invite_player(self, host: int, guest: int, room: int) -> None:
        check(host != guest)
        if self.game.variant not in PARTNER_ACT_VARIANTS:
            check(
                any(s in self.game.hands[guest] for s in view(self.game, guest).needs)
            )
        self.invite = (host, guest)
        self.where = room
        description = f"open {ROOMS[room]}" if room >= 0 else "play an item"
        fee = build_payment(self.game.variant)
        self.chat.append(f"{NAMES[host]} offers {NAMES[guest]} ${fee} to {description}")

    invite: tuple[int, int] | None = None
    required: bool = False
    duet: bool = False
    partner_opening: bool = False

    def ordinary_followup(self, p: int) -> bool:
        if self.extra_start < 0:
            return False
        allowed = followup_allowed(self.game, p, self.extra_start)
        self.extra_start = -1
        if not allowed:
            return False
        v = view(self.game, p)
        if not any(
            s in v.hand and (not v.opening_only or not v.slots[r])
            for r, s in enumerate(v.needs)
        ):
            return False
        self.bonus, self.overflow = p, -1
        self.opening_bonus = v.opening_only
        kind = "an opening item" if self.opening_bonus else "one item"
        action = "action" if self.game.variant in FREE_OPENER_VARIANTS else "ability"
        self.chat.append(f"{NAMES[p]} may place {kind} after the {action}.")
        return True

    def move(self, p: int, a: list[str]) -> None:
        check(self.retiring < 0)
        if self.bonus >= 0:
            check(self.bonus == p and a[0] in ("play", "pass"))
            check(not self.required or a[0] == "play")
            if self.duet and a[0] == "pass":
                self.guest = -1
            self.duet = False
            self.required = False
            if a[0] == "play":
                self.play(p, a[1:])
            if not self.partner_opening:
                self.where = -1
            self.partner_opening = False
            self.only = ""
            self.opening_bonus = False
            self.bonus, self.guest = self.guest, -1
            if self.bonus < 0:
                self.exclude_room = -1
                if self.ordinary_followup(self.host):
                    return
                self.turn += 1
                if len(self.game.hands[self.host]) > 7:
                    self.overflow = self.host
            return
        self.host = p
        self.extra_start = (
            len(self.game.logs)
            if self.game.variant in FREE_OPENER_VARIANTS
            or (self.game.variant in FOLLOW_UP_VARIANTS and a[0] == "use")
            else -1
        )
        super().move(p, a)
        if self.game.variant in SETUP_PAY and a[0] == "search" and self.bonus == p:
            self.required = True
        if self.bonus >= 0 or self.invite or self.prize or self.request:
            if a[0] != "search":
                self.turn -= 1
                self.overflow = -1
        elif not self.raid and self.drafting < 0 and self.ordinary_followup(p):
            self.turn -= 1

    def order_pack(self, p: int, line: str) -> None:
        tokens = line.split()
        check(p == self.drafting and bool(tokens) and tokens[0] == "pick")
        indices = [int(n) - 1 for n in tokens[1:]]
        check(sorted(indices) == list(range(len(self.pack))))
        g = self.game
        check(tuple(g.raw(5)) == self.pack)
        g.hands[p].extend(self.pack[i] for i in indices[:2])
        g.deck.extend(self.pack[i] for i in reversed(indices[2:]))
        self.drafting, self.pack = -1, ()
        if len(g.hands[p]) > 7:
            self.overflow = p
        self.chat.append(f"{NAMES[p]} kept cards and arranged the rest.")
        if self.ordinary_followup(p):
            self.turn -= 1

    def submit(self, p: int, line: str) -> None:
        if self.retiring >= 0:
            tokens = line.split()
            check(p == self.retiring and len(tokens) == 2 and tokens[0] == "retire")
            retire_ability(self.game, p, tokens[1])
            cap = ABILITY_CAP.get(self.game.variant, 99)
            if len(self.game.owns[p]) <= cap:
                self.retiring = -1
            self.expire_retired_deals()
            self.chat.append(f"{NAMES[p]} retired {DECK[tokens[1]]['Ability']}.")
            return
        if self.request:
            self.resolve_request(p, line)
            return
        if self.prize:
            self.resolve_prize(p, line)
            return
        if self.drafting >= 0:
            self.order_pack(p, line)
            return
        if self.invite and line in ("join", "decline"):
            self.answer_invitation(p, line)
            return
        check(not self.invite)
        super().submit(p, line)

    def answer_invitation(self, p: int, line: str) -> None:
        assert self.invite
        host, guest = self.invite
        check(p == guest)
        if line == "join":
            if self.where >= 0:
                check(
                    any(
                        s in self.game.hands[p] for s in matching(self.game, self.where)
                    )
                )
            choice = next(
                m for m in options(view(self.game, host), "20G") if m.room == self.where
            )
            execute(self.game, host, "20G", choice, guest)
            self.bonus, self.guest = guest, host
            self.required = True
            self.partner_opening = self.where >= 0
        else:
            self.where = -1
            self.close_ability(host)
        self.invite = None
        self.game.seen.add("20G")

    def ask_player(self, p: int, k: str, name: str, rival: int) -> None:
        check(p != rival and legal(view(self.game, p), k))
        self.request = p, rival, name, k
        self.game.seen.add(k)
        self.chat.append(f"{NAMES[p]} asks {NAMES[rival]} for {name}.")

    def resolve_request(self, p: int, word: str) -> None:
        assert self.request
        actor, rival, wanted, card = self.request
        price = 2 if card == "17L" else 0
        check(p == rival and word in ("give", "refuse"))
        if card == "20G":
            self.settle_sponsored_item(actor, rival, wanted, word == "give")
            return
        g = self.game
        if word == "give":
            sell(g, actor, p, wanted, price)
            self.chat.append(f"{NAMES[p]} gave {NAMES[actor]} {wanted}.")
        elif price:
            g.draw(actor, 2)
            self.chat.append(f"{NAMES[p]} refused. {NAMES[actor]} draws two.")
        else:
            g.notes[actor].append(", ".join(g.hands[p]))
            g.record(actor, "show_hand", target=p, hand=g.hands[p].copy())
            self.chat.append(
                f"{NAMES[p]} showed their hand privately to {NAMES[actor]}."
            )
        self.request = None
        v = view(g, actor)
        if not price and any(x in v.hand for x in v.needs):
            self.bonus = actor
            if g.variant not in FREE_OPENER_VARIANTS:
                self.extra_start = -1
        elif word == "give" and wanted in v.needs:
            self.bonus, self.only = actor, wanted
            if g.variant not in FREE_OPENER_VARIANTS:
                self.extra_start = -1
        else:
            self.close_ability(actor)

    def offer_prize(
        self, p: int, real: str, claim: str, rival: str, price: int, hidden: bool
    ) -> None:
        real, claim, rival_id = item(real), item(claim), seat(rival)
        check(real in self.game.hands[p] and rival_id != p and price >= 0)
        self.game.seen.add("14L" if hidden else "4L")
        self.prize = p, rival_id, real, claim, price, hidden
        description = ("a face-down " if hidden else "") + claim
        self.chat.append(f"{NAMES[p]} offers {description} to {rival} for ${price}.")

    def resolve_prize(self, p: int, word: str) -> None:
        assert self.prize
        actor, rival, real, _, price, hidden = self.prize
        check(p == rival and word in ("buy", "decline"))
        if word == "buy":
            sell(self.game, rival, actor, real, price)
            self.chat.append(f"{NAMES[rival]} paid ${price} for the item.")
        else:
            self.chat.append(f"{NAMES[rival]} declined the offer.")
        self.prize = None
        if hidden:
            self.game.draw(actor, 3 if word == "buy" else 1)
        elif word == "buy":
            self.bonus = actor
            if self.game.variant not in FREE_OPENER_VARIANTS:
                self.extra_start = -1
            return
        else:
            self.game.draw(actor, 2)
        self.close_ability(actor)

    def settle_sponsored_item(
        self, actor: int, rival: int, wanted: str, agreed: bool
    ) -> None:
        if agreed:
            v = view(self.game, actor)
            move = next(
                m
                for m in options(v, "20G")
                if m.room == self.where and m.item == wanted
            )
            execute(self.game, actor, "20G", move, rival)
            self.bonus, self.only, self.required = actor, wanted, True
            self.chat.append(f"{NAMES[rival]} gave {wanted} for $4 from the bank.")
        else:
            self.game.draw(actor)
            self.where = -1
            self.chat.append(f"{NAMES[rival]} declined. {NAMES[actor]} draws one.")
            self.close_ability(actor)
        self.request = None

    def close_ability(self, actor: int) -> None:
        if not self.ordinary_followup(actor):
            self.turn += 1
            if len(self.game.hands[actor]) > 7:
                self.overflow = actor
