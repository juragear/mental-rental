# Watch four housemates

Open the [recording](../../outputs/cards/open/communal/company/agents/Watch.html) in a browser. It works offline. [The Monstera offer](../../outputs/cards/open/communal/company/agents/Watch.html#step=40), [the bathroom switch](../../outputs/cards/open/communal/company/agents/Watch.html#step=74) and [the final promise](../../outputs/cards/open/communal/company/agents/Watch.html#step=100) are also in **Jump to**.

- Use Space to play or pause. Use the slider, arrow keys or a chat message to seek. Press R to replay just that step. Home and End go to the start and the latest step.
- Click the current move for individual transfers, the card fan for a hand or an installed card for its supply and activation. **See bill** gives the revealed bids and actual charges. The chat contains informal pledges.
- **Movement** counts draws, installs, removals, discarded events and completed sales up to the current step. Expand the draw list to see which cards made it onto the board. A draw on the last turn has much less time to get played. Multiple cards moved in one step may indicate extra handling. Animation duration is illustrative and cannot measure human play time.
- The viewer reconstructs each state from the original agent commands. It validates the public log, offers and ending before displaying anything. The original game is already over. No model calls are made on playback.

## Follow the pieces

Restart to deal the opening hands. One coin represents $1 and one star represents 1 VP on a player mat. The bank shows a supply of each. A bedroom furnishing has a dotted input on the left and a solid supply symbol on the right. Hover or focus a furnishing to highlight its sources. Click to inspect installed connections. The rent box shows the amount collected on a rent step.

The [Links 2 game](../../outputs/cards/open/communal/company/links/Watch.html#step=47) and the [rival bot game](../../outputs/cards/open/communal/company/links/Rivals.html#step=101) have simulated chat. Use **Jump to → Conflict** to find deliberate invitation switches and targeted removals. [Rebuild both examples](../../outputs/cards/open/communal/company/links/README.md) before running browser checks.

## Watch another agent game

Use a trusted laptop. The observer can inspect all four hands. Give each agent only its own seat commands. The observer never receives the deck order, unrevealed bids or a running game's seed. All clients share a local workspace by agreement, without per-seat access controls.

From the repository root, choose an unused game name and run the following in the base Python environment.

```sh
export PYTHONPATH=src
python -m mental_rental.agent_table --game kitchen2 new links2
python -m mental_rental.agent_watch --game kitchen2 --serve
```

Use just `new` for the original Company deck, `new links` for the first experiment or `new links2` for the smaller payouts. Use a fresh name each time.

Open [the local viewer](http://127.0.0.1:8784/). Four separate agent sessions must still make decisions. Use the [player brief](../../outputs/cards/open/communal/company/agents/play.txt) with the same game name before each seat. For example, P1 can run these commands in a separate terminal.

```sh
PYTHONPATH=src python -m mental_rental.agent_table --game kitchen2 P1 show
PYTHONPATH=src python -m mental_rental.agent_table --game kitchen2 P1 wait
```

The viewer follows new entries automatically. Seek or pause to stop following. **Go live** catches up. Ctrl+C stops the observer without removing the game. Export a standalone snapshot after play or rebuild the original archive with the last command.

```sh
PYTHONPATH=src python -m mental_rental.agent_watch --game kitchen2
PYTHONPATH=src python -m mental_rental.agent_watch
```

The exporter writes beside the corresponding JSON in `outputs/cards/open/communal/company/agents/`. The default is `live.json` → `Watch.html`. A named game gets its own JSON and HTML. To rerun browser checks on the archived game, use a Python environment containing Playwright and Chromium.

```sh
PYTHONPATH=src python notebooks/agent_watch/browser_check.py
```

## Physical tracking in Icon 1

[Try the upkeep study](../../outputs/playtests/upkeep/index.html). Fresh standalone Icon exports use a manual perimeter track. Click or drag each highlighted player's coin to the new space, or set the strike dial when the household misses rent. Switch to Automatic to let the replay move the pieces. Press R to pick a step up again. Share a `#move=49` link for a manual step, or `#step=49` to see the outcome.

Readouts in House chat are reconstructed from the VP sources on each committed action. The speaker uses an installed English voice if available. Inspection includes cash transfers, bedroom credits and a running balance for rent. Movement adds counted actions through the current step. The live observer retains its existing automatic behaviour.
