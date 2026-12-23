"""One private console per independent player. Never choose a move or a bid for them."""

import json
from pathlib import Path
import re
import sys
import time

from .agent_table import ROOT, fresh, recording, session
from .bedrooms import SEATS
from .housemates import brief
from .hand_limit import supports_limit
from .variety_print import ADAPTIVE_EDITIONS


def parse(text: str) -> list[str]:
    text = text.strip()
    if not text:
        raise ValueError("Expected a move")
    if text.startswith(("offer ", "buy ", "cancel ")):
        return text.split()
    if text.startswith("say "):
        return ["say", text[4:]]
    if text.startswith("!"):
        return ["answer", *text[1:].split(maxsplit=1)]
    if text.isdecimal():
        return ["bid", text]
    if m := re.match(r"^(\d{1,5}):(.+)", text):
        text = f"{m[2]} [rent ${int(m[1])}]"
    return ["at", text]


def step(path: Path, p: str, text: str) -> str:
    request = ["panel"]
    if text == "show":
        request = ["show"]
    elif text:
        for part in text.split("|"):
            try:
                args = parse(part)
                session(path, p, args)
            except ValueError as exc:
                return f"Rejected {exc}\n" + str(session(path, p, ["refresh"]))
            if args[0] in ("offer", "buy", "cancel", "say"):
                request = ["refresh"]
            else:
                request = ["panel"]
    for _ in range(600):
        message = session(path, p, request)
        if message is not None:
            return message
        time.sleep(0.2)
    return "Waiting. Call again without a move."


def rematch(
    path: Path,
    seed: int,
    edition: str = "adaptive",
    *,
    players: int = 4,
    experiment: str = "",
) -> None:
    """Start a matched table. An existing recording is never overwritten."""
    if edition not in ADAPTIVE_EDITIONS:
        raise ValueError("Expected one of " + ", ".join(ADAPTIVE_EDITIONS))
    game = fresh(seed, edition, players=players)
    if experiment:
        if not supports_limit(edition, experiment):
            raise ValueError("Unsupported table experiment")
        game["experiment"] = experiment
    with path.open("x", encoding="utf-8") as out:
        json.dump(game, out, ensure_ascii=False)


def main() -> None:
    if len(sys.argv) not in (3, 4) and not (
        len(sys.argv) == 5 and sys.argv[2] == "icon"
    ):
        raise SystemExit(
            "variety_seat GAME new | adaptive/pairs/bonus/icon/social7/weeks/weeks20/initiative SEED | icon SEED players | P1..P4 [command]"
        )
    _, slug, p, *commands = sys.argv
    path = recording(slug)
    if p in ADAPTIVE_EDITIONS and commands:
        ROOT.mkdir(parents=True, exist_ok=True)
        players = int(commands[1]) if len(commands) == 2 else 4
        rematch(path, int(commands[0]), p, players=players)
        print(f"Dealt {players} private hands for {p.title()} 1.")
        return
    if p == "new" and not commands:
        ROOT.mkdir(parents=True, exist_ok=True)
        print(session(path, "new", ["variety"]))
        return
    if p not in SEATS:
        raise SystemExit("Expected P1..P4")
    if commands == ["brief"]:
        print(brief(p, len(json.loads(path.read_text())["state"]["points"])))
        return
    print(step(path, p, commands[0] if commands else ""))


if __name__ == "__main__":
    main()
