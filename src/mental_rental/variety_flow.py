"""A choice pauses a staged turn. Re-stage its exact inputs when the named seat responds."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .model import Data
from .variety_cards import card

if TYPE_CHECKING:
    from .bedrooms import Home


class Question(ValueError):
    """Player-specific menu, never a reference to the staged table or future cards."""

    def __init__(
        self, player: str, prompt: str, options: list[str], low: int = 0, high: int = 0
    ) -> None:
        super().__init__(f"{player} must choose: {prompt}")
        self.player = player
        self.prompt = prompt
        self.options = options.copy()
        self.low = low
        self.high = high
        self.hand: list[str] = []
        self.cash = 0
        self.context = ""
        self.trim = False


@dataclass
class Effect:
    s: "Home"
    p: str
    q: str
    room: str
    item: str
    key: str
    answers: list[tuple[str, str]]
    used: int = 0
    flows: list[Data] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reveals: list[str] = field(default_factory=list)

    def _answer(self, question: Question) -> str:
        p = question.player
        if p not in self.s.hands:
            raise ValueError("Unknown respondent")
        if self.used == len(self.answers):
            question.hand = self.s.hands[p].copy()
            question.cash = self.s.cash[p]
            question.context = f"{self.p} using {self.key} {card(self.key).name} via {self.item} in {self.room}"
            raise question
        actor, choice = self.answers[self.used]
        if actor != p or not isinstance(choice, str):
            raise ValueError("Response from wrong seat or malformed answer")
        self.used += 1
        return choice

    def ask(self, p: str, prompt: str, options: list[str]) -> str:
        if not options:
            raise ValueError("No legal responses")
        if len(options) == 1:
            return options[0]
        answer = self._answer(Question(p, prompt, options))
        if answer not in options:
            raise ValueError(f"Use one of {options}")
        return answer

    def amount(self, p: str, prompt: str, low: int, high: int) -> int:
        if low > high:
            raise ValueError("Infeasible amount")
        if low == high:
            return low
        answer = self._answer(Question(p, prompt, [], low, high))
        try:
            number = int(answer)
        except ValueError:
            raise ValueError("Enter a whole amount") from None
        if str(number) != answer or not low <= number <= high:
            raise ValueError(f"Choose an amount from {low} to {high}")
        return number

    def hand(self, p: str) -> list[str]:
        return [k for k in self.s.hands[p] if card(k).slots]

    def note(self, message: str) -> None:
        self.notes.append(message)

    def reveal(self, k: str) -> None:
        self.reveals.append(k)

    def _pile(self, location: str) -> list[str]:
        if location in self.s.hands:
            return self.s.hands[location]
        if location == "discard":
            return self.s.discard
        if location == "deck":
            return self.s.deck
        if location in self.s.rooms:
            return self.s.rooms[location]
        raise ValueError("Invalid card location")

    def move(self, k: str, src: str, dst: str) -> None:
        origin, target = self._pile(src), self._pile(dst)
        if src == dst or k not in origin or not card(k).slots:
            raise ValueError("Invalid furnishing transfer")
        origin.remove(k)
        target.append(k)
        self.flows.append(dict(kind="card", src=src, dst=dst, card=k, amount=1))

    def pay(self, src: str, dst: str, n: int) -> None:
        if type(n) is not int or n < 0 or src == dst:
            raise ValueError("Invalid transfer")
        if not n:
            return
        if src != "bank":
            if self.s.cash[src] < n:
                raise ValueError("Insufficient cash")
            self.s.cash[src] -= n
        if dst != "bank":
            self.s.cash[dst] += n
        self.flows.append(dict(kind="cash", src=src, dst=dst, card="", amount=n))

    def draw(self, p: str, n: int = 1) -> list[str]:
        cards = self.s.deck[:n]
        for k in cards:
            self.move(k, "deck", p)
        return cards

    def gain(self, p: str, vp: int = 0, cash: int = 0, draws: int = 0) -> None:
        self.s.points[p] += vp
        self.pay("bank", p, cash)
        self.draw(p, draws)

    def outcome(self, p: str, cash: int, vp: int) -> Data:
        draws = sum(f["src"] == "deck" and f["dst"] == p for f in self.flows)
        return dict(vp=self.s.points[p] - vp, cash=self.s.cash[p] - cash, draws=draws)
