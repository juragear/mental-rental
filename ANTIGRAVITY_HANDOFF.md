# Mental Rental development handoff

## Goal

Continue balancing the physical four-player negotiation game toward a 9/10 playtest. Make the ending meaningful for players who are behind, preserve secret rent, and keep the turn and physical upkeep simple. Let agents make their own decisions and rate the game individually. Use the seeded Python runs for balance and the live agent games for experience. Verify before promoting a version. Keep the current printable version available.

Read [AGENTS.md](AGENTS.md) and [README.md](README.md) first. Gameplay lives in typed Python under `src/mental_rental`. There is no Git checkout in this local folder. Preserve the workbook, card IDs, and old experiment replays. Keep functions to 60 physical lines and avoid recursion. The user prefers short updates, small changes, and evidence before rule changes.

## What to pick up

1. **Resume the One Move $32 finale if you can seat four independent agents.** Seed 301138. The local command tape ends after Mina’s week-eight second action. Jules and Frankie still have a turn, then all four need to lock secret rent. The house is at two strikes. No winner, final rent, or ratings exist yet. Continue the original command tape if four players can resume, or label it an incomplete session and run a fresh table. Keep the four seats independent and use each seat’s own player view. If replacing player agents midgame, record that in the review.
2. **Playtest Sponsored Item at the same seed.** It changes only Build a Following within One Move $32. A housemate can supply a matching item for $4 from the bank. The actor then makes one placement. A refusal gives the actor one draw. This keeps a reason to deal and removes the two-item shortcut. The implementation, seeded simulation, rule sheet, and trial driver are ready. It still needs a live playtest. Ask what players could do on their last turn and whether Rental Reference takes over the same role.
3. **Keep the printable choice based on the results.** Flexible $36 has the strongest completed four-agent fun score, 8.5/10. The current 9/10 goal is open. Once a candidate earns that score, test another seed for repeatability and update the two-page A4 rules, deck data, and replay links.

## Current evidence

| Version | Evidence |
| --- | --- |
| Flexible $36 | Completed four-agent game averaged 8.5 fun, 9.25 negotiation, and 8.25 endgame. This remains the recommended playable printout. |
| Any Order | 8.0 fun, 7.0 endgame. In one week all five open rooms needed Pizza among their last two items. |
| Two Items with free opening | 8.0 fun, 9.25 negotiation, 8.25 pacing, 6.75 endgame, 6.5 upkeep. 42 finishes at the live table, with all rooms closed at the start of six actions. |
| One Move $32 | 17 evictions in 240 paired bot games. The partial live tape has 62 main turns, 36 finishes, one turn starting with all rooms closed, and 22 uses or copies of Build a Following. Rent took two strikes by week six. |
| Sponsored Item | 672 completions in last active weeks across 240 bot starts versus 682 for original One Move $32. The bot rarely values these negotiated powers the way live agents do. Live ratings are needed. |
| Room Perks | Reduced average ending ability holdings from 7.6 to 2.5, with final-week Work rising from 107 to 251 across 240 games. Keep accumulated abilities for the next live comparison. |

## Run it locally

```sh
ruff format --check src tests
ruff check src tests
mypy src
pytest -q

# Examples of the per-seat consoles
python3 tmp/open_door_one_move_32.py Jules
python3 tmp/open_door_sponsored_item.py Frankie

# Render the current tape or reproduce the paired study
PYTHONPATH=src python3 outputs/playtests/moving_out/live_replay.py --open-door-one-move-32
PYTHONPATH=src python3 outputs/playtests/moving_out/deadline_report.py --open-door-sponsored-item-holdout
```

Last full check passed **1,749 tests** and **360 recorded simulation games reproduced exactly**. The workbook hash matches the Phase 0 audit. The partial live replay has no final result.

## Reference files

- [Printable Flexible $36 rules](output/pdf/Mental-Rental-05.9-Open-Door-Flexible-Playtest.pdf) and [completed agent ratings](outputs/playtests/moving_out/agent-review.md)
- [Experiment report and reproducibility](outputs/playtests/moving_out/trial-moving-out-05.9-keys/README.md)
- [Partial One Move replay](outputs/playtests/moving_out/open-door-one-move-32-301138/index.html), [authoritative command tape](tmp/open_door_one_move_32_log.jsonl), and [seat instructions](tmp/open_door_one_move_32_rules.txt)
- [Sponsored Item rules](outputs/playtests/moving_out/trial-moving-out-05.9-open-door-sponsored-item/table-rules.md), [deck](outputs/playtests/moving_out/trial-moving-out-05.9-open-door-sponsored-item/deck.csv), and [seat instructions](tmp/open_door_sponsored_item_rules.txt)
- [Rules and state](src/mental_rental/moving.py), [live referee](src/mental_rental/five_live.py), [ability handling](src/mental_rental/moving_five.py), and [focused tests](tests/test_four.py)

Save each completed table’s command tape, browser replay, transcript and individual scores for fun, strategy, negotiation, bluffing, room variety, abilities, pacing, comeback, endgame and ease of upkeep. Report incomplete sessions as incomplete. For future GitHub work, use one independently verifiable change per ticket and keep the paired results with it.
