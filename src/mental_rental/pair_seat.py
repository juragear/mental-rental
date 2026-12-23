"""Two independent local tables for the same four trusted players. No strategy."""

import sys
import time

from .agent_table import recording, session
from .bedroom_cards import get_card
from .bedrooms import SEATS

GAMES = ("cedar", "maple")


def annotate(line: str) -> str:
    """Public supplies and recipe inputs are printed on the installed pieces."""
    if " [" not in line or "]" not in line or line.startswith("M"):
        return line
    left, _, rest = line.partition("[")
    stock, _, end = rest.partition("]")
    if left[:2] not in SEATS:
        return line
    items = []
    for token in stock.split():
        card = get_card(token.split(":")[0], "links2")
        items.append(f"{token}<{card.needs}")
    return f"{left}[{' '.join(items)}]{end}"


def compact(message: str) -> str:
    """Number without a decimal still skips activation. Never hide an option."""
    text, actions = [], []
    for line in message.splitlines():
        if line[:1].isdigit():
            actions.append(
                line.replace(" | ", "|").replace(" remove ", " -").replace("Play ", "")
            )
        elif line.startswith("links2 "):
            text.append(line)
        else:
            text.append(annotate(line))
    return "\n".join(text + ["  ".join(actions)])


def play(p: str, game: str, instructions: str) -> bool:
    """Submit before waiting so neither table holds up the other."""
    for part in instructions.split("|"):
        if part.strip() in ("", "-"):
            continue
        args = part.split()
        if args[0] == "say":
            args = ["say", " ".join(args[1:])]
        elif args[0] not in ("buy", "offer", "cancel", "bid", "play"):
            raise ValueError("Expected a table command")
        try:
            session(recording(game), p, args)
        except ValueError as exc:
            print(game, "Rejected", exc)
            return False
    # A purchase can change every move index. Show the refreshed menu now,
    # even when the player already finished the turn at the other table.
    return not instructions.split("|")[-1].strip().startswith("buy ")


def main() -> None:
    p, *commands = sys.argv[1:]
    if p not in SEATS or len(commands) not in (0, 2):
        raise ValueError("Seat and optionally a command per table")
    wait = [play(p, g, a) for g, a in zip(GAMES, commands or ["-", "-"])]
    for g in GAMES:
        while True:
            msg = session(recording(g), p, ["wait" if all(wait) else "show"])
            if msg is not None:
                print(g.upper(), compact(msg), flush=True)
                break
            time.sleep(0.35)


if __name__ == "__main__":
    main()
