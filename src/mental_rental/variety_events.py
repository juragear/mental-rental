"""Variety 1 events and decisions requiring both sides of an exchange."""

from .variety_cards import card
from .variety_flow import Effect


def choose(x: Effect, p: str, prompt: str, keys: list[str]) -> str:
    """Let only the owner select a card. Declining never reveals their hand."""
    answer = x.ask(p, prompt, ["pass", *keys])
    return "" if answer == "pass" else answer


def yes(x: Effect, p: str, prompt: str) -> bool:
    return x.ask(p, prompt, ["no", "yes"]) == "yes"


def split(x: Effect, total: int) -> int:
    own = x.amount(
        x.p, f"How much of ${total} do you keep? {x.q} gets the rest.", 0, total
    )
    if own:
        x.gain(x.p, cash=own)
    if total > own:
        x.gain(x.q, cash=total - own)
    x.note(f"{x.p} kept ${own} and gave {x.q} ${total - own}.")
    return own


def swap(x: Effect, points: int) -> bool:
    """Allow an offer, counter-card and final approval before anything changes hands."""
    p, q = x.p, x.q
    if not q:
        return False
    a = choose(x, p, f"Offer {q} a swap for {points} VP each?", x.hand(p))
    if not a:
        return False
    b = choose(
        x,
        q,
        f"{p} offers {card(a).name}. Trade which card for {points} VP each?",
        x.hand(q),
    )
    if not b or not yes(x, p, f"Trade {card(a).name} for {q}’s {card(b).name}?"):
        x.note("The card swap fell through.")
        return False
    x.move(a, p, q)
    x.move(b, q, p)
    x.note(f"{p} traded {card(a).name} to {q} for {card(b).name}.")
    return True


def sale(x: Effect, goods: list[str], *, anyone: bool = False, bonus: int = 0) -> bool:
    """The actor offers a card and names a price. The buyer can decline."""
    buyers = [t for t in x.s.seats if t != x.p and x.s.cash[t] and (anyone or t == x.q)]
    if not buyers:
        return False
    k = choose(x, x.p, "Offer a furnishing for sale?", goods)
    if not k:
        return False
    q = x.ask(x.p, "Offer it to whom?", buyers)
    amount = x.amount(x.p, f"Price for {q} to buy {card(k).name}?", 1, x.s.cash[q])
    offer = f"{x.p} offers {card(k).name} for ${amount}."
    if not yes(x, q, offer + (f" Both get ${bonus} back." if bonus else "") + " Buy?"):
        x.note(f"{q} declined {x.p}’s offer.")
        return False
    x.pay(q, x.p, amount)
    x.move(k, x.p, q)
    x.note(f"{q} bought {card(k).name} from {x.p} for ${amount}.")
    return True


def _coffee(x: Effect) -> None:
    own = split(x, 6)
    if own == 3:
        x.gain(x.p, vp=1)
        x.gain(x.q, vp=1)
    else:
        x.gain(x.p if own < 3 else x.q, vp=2)


def _movie(x: Effect) -> None:
    snacks = x.s.cash[x.q] >= 2 and yes(
        x,
        x.q,
        f"Pay {x.p} $2 for 1 VP and a draw each? Otherwise they score 2 and you draw.",
    )
    if snacks:
        x.pay(x.q, x.p, 2)
        x.note(f"{x.q} bought snacks for $2.")
    x.gain(x.p, vp=1 if snacks else 2, draws=int(snacks))
    x.gain(x.q, vp=int(snacks), draws=1)


def _makeover(x: Effect) -> None:
    k = choose(
        x,
        x.p,
        "Remove a furnishing for 2 VP, or pass for 1 VP each?",
        x.s.rooms[x.room],
    )
    if k:
        x.move(k, x.room, "discard")
        x.note(f"{x.p} removed {card(k).name}.")
        x.gain(x.p, vp=2)
    else:
        x.gain(x.p, vp=1)
        x.gain(x.q, vp=1)


def _clean(x: Effect) -> None:
    for p in (x.p, x.q):
        x.gain(p, vp=1)
        k = choose(
            x, p, "Sell one furnishing to the bank at its printed price?", x.hand(p)
        )
        if k:
            x.move(k, p, "discard")
            x.gain(p, cash=card(k).price)
            x.note(f"{p} sold {card(k).name} to the bank for ${card(k).price}.")


def _clothes(x: Effect) -> None:
    if swap(x, 2):
        x.gain(x.p, vp=2)
        x.gain(x.q, vp=2)
    else:
        x.gain(x.p, vp=1)


def _meal(x: Effect) -> None:
    both = True
    for p in (x.p, x.q):
        x.gain(p, vp=1)
        if both:
            items = [k for k in x.hand(p) if "R05" in card(k).places]
            key = choose(
                x,
                p,
                "Reveal a kitchen furnishing to earn $3 each if both reveal?",
                items,
            )
            if key:
                x.reveal(key)
                x.note(f"{p} showed {card(key).name}.")
            else:
                both = False
    if both:
        x.gain(x.p, cash=3)
        x.gain(x.q, cash=3)


def _party(x: Effect) -> None:
    points = 2 if sum(card(k).slots for k in x.s.rooms[x.room]) == 3 else 1
    x.gain(x.p, vp=points)
    x.gain(x.q, vp=points)


def _noise(x: Effect) -> None:
    x.gain(x.p, vp=2)
    name = card(x.item).name
    if x.s.cash[x.q] >= 2 and yes(x, x.q, f"Pay {x.p} $2 to save {name}?"):
        x.pay(x.q, x.p, 2)
        x.note(f"{x.q} paid {x.p} $2 to save {name}.")
    else:
        x.move(x.item, x.room, "discard")
        x.note(f"The complaint cost the house its {name}.")


def _rescue(x: Effect) -> None:
    q = x.q
    if yes(
        x,
        x.p,
        f"Ask {q} for a two-slot item to score 2 VP each instead of 1 VP and $3 each?",
    ):
        goods = [k for k in x.hand(q) if card(k).slots == 2]
        k = choose(
            x,
            q,
            f"Give {x.p} a two-slot item for 2 VP each instead of 1 VP and $3 each?",
            goods,
        )
        if k:
            x.move(k, q, x.p)
            x.note(f"{q} gave {x.p} {card(k).name}.")
            x.gain(x.p, vp=2)
            x.gain(q, vp=2)
            return
    x.gain(x.p, vp=1, cash=3)
    x.gain(q, vp=1, cash=3)


def _deadline(x: Effect) -> None:
    goods = x.hand(x.p)
    if len(goods) >= 2:
        a = choose(
            x, x.p, "Discard two for 2 VP or pass for $6? Choose the first.", goods
        )
        if a:
            b = x.ask(x.p, "Which second furnishing?", [k for k in goods if k != a])
            x.move(a, x.p, "discard")
            x.move(b, x.p, "discard")
            x.note(f"{x.p} discarded {card(a).name} and {card(b).name}.")
            x.gain(x.p, vp=2)
            x.gain(x.q, cash=3)
            return
    x.gain(x.p, cash=6)


EVENTS = {
    "O04#1": _coffee,
    "O07#1": _movie,
    "O08#1": _makeover,
    "O18#1": _clean,
    "O18#2": _clothes,
    "O21#1": _meal,
    "O36#1": _party,
    "O36#2": _noise,
    "O39#1": _rescue,
    "O50#1": _deadline,
}
