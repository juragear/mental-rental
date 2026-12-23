"""Optional Icon 1 experiments. Finish the action before requesting any discards."""

from .bedrooms import Home, stage, validate
from .model import Data
from .variety_flow import Question
from .variety_print import SOCIAL7_EDITIONS

VERSION = "hand5-v1"
LIMIT = 5
OWN_TURN = "hand7-own-turn-v1"
OWN_LIMIT = 7
EXPERIMENTS = (VERSION, OWN_TURN)


def supports_limit(edition: str, variant: str) -> bool:
    return (edition == "icon" and variant in EXPERIMENTS) or (
        edition in SOCIAL7_EDITIONS and variant == OWN_TURN
    )


def _trim(
    s: Home, answers: object, players: tuple[str, ...], limit: int
) -> list[list[str]]:
    if not isinstance(answers, list):
        raise ValueError("Expected a list of discard choices")
    drops: list[list[str]] = []
    for p in players:
        hand = s.hands[p]
        while len(hand) > limit:
            if len(drops) == len(answers):
                q = Question(p, f"Discard {len(hand) - limit} to keep {limit}", hand)
                q.context = "Hand limit"
                q.hand = hand.copy()
                q.cash = s.cash[p]
                q.trim = True
                raise q
            pair = answers[len(drops)]
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or pair[0] != p
                or pair[1] not in hand
            ):
                raise ValueError(f"Choose a discard from {p}'s own hand")
            key = pair[1]
            hand.remove(key)
            s.discard.append(key)
            drops.append([p, key])
    if len(drops) != len(answers):
        raise ValueError("Excess discard choices")
    return drops


def limited_stage(s: Home, body: Data, variant: str = VERSION) -> tuple[Home, Data]:
    if not supports_limit(s.edition, variant):
        raise ValueError("Expected a supported Icon hand limit")
    own = variant == OWN_TURN
    if not own and any(len(hand) > LIMIT for hand in s.hands.values()):
        raise ValueError("Hand Five requires Icon and hands of at most five")
    move = body.copy()
    eligible = ("turn",) if own else ("turn", "deal")
    if move.get("type") not in eligible:
        if "drops" in move:
            raise ValueError("This action cannot require a discard")
        return stage(s, move)
    choices = move.pop("drops", [])
    after, row = stage(s, move)
    players = (s.active,) if own else s.seats
    if drops := _trim(after, choices, players, OWN_LIMIT if own else LIMIT):
        row["drops"] = drops
        validate(after)
    return after, row


def resolve(s: Home, body: Data, variant: str = "") -> tuple[Home, Data]:
    if variant in EXPERIMENTS:
        return limited_stage(s, body, variant)
    if variant != "":
        raise ValueError("Unknown table experiment")
    return stage(s, body)
