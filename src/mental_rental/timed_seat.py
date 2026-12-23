"""Time two independent tables with one player per seat. Never select a policy."""

import sys
import time

from .agent_table import recording, session
from .bedrooms import SEATS


def send(seat: str, game: str, request: str) -> bool:
    if request == "-":
        return True
    try:
        for piece in request.split("|"):
            item = piece.strip()
            if item.startswith(("offer ", "buy ", "cancel ")):
                args = item.split()
            elif item.startswith("say "):
                args = ["say", item[4:]]
            elif item.isdecimal():
                args = ["bid", item]
            else:
                args = ["at", item]
            session(recording(game), seat, args)
    except (ValueError, KeyError) as exc:
        print(game, "Rejected", exc, flush=True)
        return False
    return request.split("|")[-1].strip().split(" ")[0] not in (
        "buy",
        "offer",
        "say",
        "cancel",
    )


def main() -> None:
    p, pair, *commands = sys.argv[1:]
    if (
        p not in SEATS
        or pair not in ("base", "visit", "tradein")
        or len(commands) not in (0, 2)
    ):
        raise ValueError("Pass P1..P4, base/visit/tradein, optional two moves")
    games = [pair + "-one", pair + "-three"]
    wait = [send(p, g, a) for g, a in zip(games, commands or ["-", "-"], strict=True)]
    for game in games:
        action = "panel" if all(wait) else "refresh"
        while (msg := session(recording(game), p, [action])) is None:
            time.sleep(0.2)
        print(game, msg, flush=True)


if __name__ == "__main__":
    main()
