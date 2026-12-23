"""Rotate identifiers without changing any baseline deal, room or turn position."""

from pathlib import Path
from .model import SCENARIO, load_rules
from .simulation import simulate
from .experiments import export, player_rows


def check_names(dest: Path, rotating: bool = False) -> None:
    rows = []
    for seed in range(32):
        opening: list[tuple[str, list[str]]] = []
        for rotation in range(4):
            r = load_rules(scenario=SCENARIO.with_name("secret.json"))
            if rotating:
                r.scenario["helper_order"] = "rotating-v1"
            seats = r.scenario["seats"]
            r.scenario["seats"] = seats[rotation:] + seats[:rotation]
            g = simulate(seed, r)
            deal = [
                (g.start.players[p].room, g.start.players[p].hand)
                for p in g.start.order
            ]
            if opening and deal != opening:
                raise ValueError("Opening changed")
            opening = deal
            for row in player_rows(r, g, "baseline", ""):
                rows.append(dict(row, rotation=rotation))
    export(dest / ("rotated.csv" if rotating else "names.csv"), rows)


if __name__ == "__main__":
    import sys

    check_names(Path(sys.argv[1]), "--rotating" in sys.argv)
