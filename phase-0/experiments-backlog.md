# Mental Rental simulation backlog, phases 5–7

These draft issues use the earlier phase IDs as dependencies. Publish each heading and its bullets as one issue after review. Commands are proposed local checks for the future Python package. Keep game rules in the approved ruleset, policy preferences and search limits in experiment files, and generated data in ignored output directories. Use a labelled, approved subset for early tests. Require the card coverage gate before describing runs as full-ruleset experiments.

## Phase 5 — Decisions and negotiation

### P5-01 — Give each policy a private observation

- **Depends on** P1-05, P2-01, P3-01. **Scope** Define the typed agent input containing a read-only seat view, observable legal choices, permitted disclosures and that seat’s decision stream. Document the interface.
- **Rule and example** A player sees public possessions, banked goals, cash and their own hand. A disclosed offer may reveal one opponent card to its recipients.
- **Accept** Swapping hidden opponent cards or future draws produces identical views and target choices. Only authorised viewers see a disclosure. A policy cannot inspect future random values or mutate the engine through its inputs.
- **Verify** `pytest -q -k observation_boundary` with hidden-goal, hidden-hand, deck-order, aliasing and disclosure fixtures. **Exclude** Valuation and any use of the research ledger as agent input.

### P5-02 — Run a seeded Random Legal policy

- **Depends on** P5-01, P1-12. **Scope** Choose from a stable ordered list using the seat’s random stream, including required target and completion choices.
- **Rule and example** With both decks empty and no playable cards, the player can still Work. Free choices must terminate.
- **Accept** Four policies finish a seeded fixture at eviction or lease end. Every intent passes normal validation, one primary action executes per turn and repeated inputs reproduce the selections.
- **Verify** `pytest -q -k random_legal` with exhausted decks, full tokens and a finite free-choice loop. **Exclude** Strategic valuation and trade initiation.

### P5-03 — Compare marginal action utilities

- **Depends on** P5-01, P1-12, P4-01. **Scope** Create one deterministic scorer for observable candidate consequences. Document scales for points, rent security, survival, ownership, control, action savings, future opportunities and relative position. Weight comparable normalised changes using policy data.
- **Rule and example** F06 pays its owner before rent. Its estimated future income falls as remaining settlements decrease. An unaffordable installation never enters the legal list.
- **Accept** Each candidate exposes costs, constraints, component values and total. A fixture reproduces the documented arithmetic and stable tie choice. Unknown draws use declared estimates based on visible information.
- **Verify** `pytest -q -k utility_components` varying remaining months, available tokens and privately held goals. **Exclude** Extra tabletop currencies, model training and privileged lookahead.

### P5-04 — Select named strategies from configuration

- **Depends on** P5-03. **Scope** Provide versioned Worker, Decorator, Expansionist, Opportunist, Cooperative and Selfish presets using shared utility logic.
- **Rule and example** With a feasible installation and a rent risk, Worker may prefer Work while Decorator prefers printed points. Eviction defeats every policy.
- **Accept** Scenario parameters override weights reproducibly. Each preset has a fixture showing its intended preference, including room control, dual-use opportunities and collective risk. Reject unknown profiles and malformed overrides.
- **Verify** `pytest -q -k policy_presets` with paired candidate choices and identical seeds. **Exclude** Claims about optimality, bargaining and separate game rules per profile.

### P5-05 — Let agents bargain over disclosed bundles

- **Depends on** P5-03, P3-07. **Scope** Add the Negotiator preset, bounded candidate generation and a shared accept, reject, withdraw or counter policy. Record each party’s independent before/after utility, acceptance threshold and response.
- **Rule and example** Only the active seat initiates. A disclosed card swap can benefit both players without cash. A counter replaces prior acceptance.
- **Accept** A fixture reaches an agreed swap, another reaches a refusal, and a price counter can close at fresh unanimous consent. Repeated counters stop at configured limits. Swapping undisclosed private cards cannot affect another seat’s evaluation of identical disclosed terms.
- **Verify** `pytest -q -k bargaining_policy` with cash, non-cash, stale consent, private information and limit fixtures. **Exclude** Enforcing voluntary promises or directly mutating assets.

### P5-06 — Explain choices at three logging levels

- **Depends on** P2-01, P5-02, P5-05. **Scope** Emit minimal committed history, standard selections and evaluated candidates, or detailed private observations, targets, calculations, policy version, costs, constraints and randomness. Record the actual decision and negotiation inputs used.
- **Rule and example** A Worker chooses Work over an installation. Detailed records show the exact rent-security difference. Random Legal records its sampled choice and inapplicable utility as null.
- **Accept** Recompute a selected score and a rejected trade from detailed traces. All levels yield the same gameplay, committed event order and final state. Diagnostic records never change stream consumption or leak to policies.
- **Verify** `pytest -q -k decision_logging` across all levels, including tied candidates and counteroffers. **Exclude** Generated rationales and fabricated values for missing observations.

### P5-07 — Exercise exploitable legal strategies

- **Depends on** P5-05, P5-06. **Scope** Provide an explicitly labelled adversarial test profile for reciprocal exchanges, last-turn displacement and deliberate pre-rent spending.
- **Rule and example** A player can spend before settlement but must pay available cash when rent is collected. Repeated deals must actually change state.
- **Accept** Script each pressure case using the normal policy interface. Capture the triggering event sequence, refusal or outcome, obey search bounds and preserve all invariants. Report legal exploits separately from illegal actions.
- **Verify** `pytest -q -k adversarial_policy` with a strike-limit and repeated-swap fixture. **Exclude** Automatic rule changes and interpretation as typical human play.

## Phase 6 — Reproducible runs and analysis

### P6-01 — Run and replay a lease from the command line

- **Depends on** P1-12, P2-02, P5-06, P4-12 for full decks. **Scope** Expose `mental-rental simulate` and `mental-rental replay`. Read a versioned scenario, seed, logging level and output location. Save a complete run manifest and canonical JSONL ledger.
- **Rule and example** Four seats play two rounds per month until eviction or the twelfth settlement. A surviving full lease has 96 primary turns and one winner under the trial baseline.
- **Accept** Replay verifies the final hash and outcome. Re-running the manifest reproduces the ordered history. Reject invalid scenarios, unsupported baseline effects or mismatched source hashes with the exact cause.
- **Verify** `pytest -q -k cli_single_game` covering a surviving game, eviction, replay and invalid inputs. **Exclude** Batch scheduling, notebooks and timing measurements.

### P6-02 — Repeat independent games in a serial batch

- **Depends on** P6-01. **Scope** Add `--games`, stable per-game seed derivation and a result index with game identifiers, outcomes, paths and failure reasons.
- **Rule and example** `mental-rental simulate --games 3 --seed 42` runs three fresh households under the same versioned baseline.
- **Accept** Each manifest can run alone and reproduce its batch result. Reruns preserve order and seeds. A failed game is identifiable and excluded from completed-game counts. Avoid overwriting a previous run silently.
- **Verify** `pytest -q -k serial_batch` with repeated runs, isolated reruns and one invalid entry. **Exclude** Multiple workers and hosted compute.

### P6-03 — Export game, player and snapshot tables

- **Depends on** P6-02, P2-03. **Scope** Derive documented CSV files from manifests and ledgers. Key games by game ID, players by game and seat-holder ID, and snapshots by game and event sequence. Include ruleset hash, engine version, seed, scenario, survival, terminal month, winner and strikes, player policy and parameters, initial room and seat, final cash, score, rank, installed holdings and banked goals, plus snapshot hash and canonical state.
- **Rule and example** An eviction has no winner. A room swap must preserve the starting-room field.
- **Accept** Each completed trial has four player rows. All foreign keys resolve, terminal hashes verify, and rank and winner fields respect the configured outcome. Snapshot exports are derived research data.
- **Verify** `pytest -q -k outcome_tables` on a room swap, tie, eviction and survival. **Exclude** Writing to the ledger or assigning competitive wins to evicted players.

### P6-04 — Export decisions, offers and asset movements

- **Depends on** P6-02, P5-06. **Scope** Document CSV keys and joins. Decisions have one row per game, decision and candidate with sequence, player, month, round, selected action, candidate action and targets, utility and selection flag. Negotiations have one row per game, negotiation and offer revision with initiator, participants, terms, responses, counter count, final status and per-party utility changes. Transactions have one row per game, transaction, event sequence and movement index with source, destination, asset type, ID, quantity and reason.
- **Rule and example** A counter followed by acceptance yields two offers and movements only for the committed terms.
- **Accept** Reconcile movement totals with final cash and holdings. Preserve refusals, multiple transfers and private analysis fields. Report insufficient logging explicitly for unavailable data.
- **Verify** `pytest -q -k research_tables` with a declined offer, bundled trade and minimal log. **Exclude** Flattening privileged data into policy views.

### P6-05 — Summarise economy and action pressure

- **Depends on** P6-03, P6-04. **Scope** Add CLI summary statistics for income by source, spending by destination, rent assessed and paid, shortfalls, cash distribution, Work frequency, action mix, diversity and discretionary turns.
- **Rule and example** A player working twice in a complete baseline month used both primary actions. A month with one Work has one remaining primary action. Distinguish observed choices from forced actions using logged legal alternatives.
- **Accept** Use actual turns and completed player-months as denominators, including early exits. Report Work opportunity cost using the best logged alternative under the same policy when available. Show missing alternatives as unavailable.
- **Verify** `pytest -q -k economy_summary` against a hand-totalled fixture with an early eviction and cash transfer. **Exclude** Counting trades as wages or free actions as primary turns.

### P6-06 — Compare matched negotiation modes, experiment A

- **Depends on** P6-03, P6-04, P5-05. **Scope** Add a matched comparison command and versioned configuration for trading off, offers without counters and full negotiation. Hold assignments, opening hands, policy parameters and seed sets fixed between modes.
- **Rule and example** A refusal closes a direct offer while the full negotiation variant permits a revised price.
- **Accept** Join runs by matched replicate ID. Show survival and player win differences, offers per game and turn, offer acceptance and counter rates, committed trade counts, asset categories, declared gains, mutually beneficial refusals and pre-settlement shortfall relief. Define denominators and treat unobserved utilities as missing.
- **Verify** `pytest -q -k negotiation_modes` with matching starts, divergent endings and a zero-offer run. **Exclude** Inferring negotiation caused a win from one run.

### P6-07 — Sweep Work wages, experiment B

- **Depends on** P6-05, P6-06. **Scope** Implement `mental-rental sweep --scenario experiments/wage_sweep.json`. Apply a validated wage grid to a pinned ruleset and record effective values and hashes. Pair replicates across settings.
- **Rule and example** Four ordinary shifts at the workbook trial wage of $7 yield $28 against $24 rent before modifiers.
- **Accept** Compare survival, shortfalls, two-Work months and discretionary actions at each wage. Report sample sizes and retention of identical non-wage inputs. Invalid grid entries fail clearly.
- **Verify** `pytest -q -k wage_sweep` with the baseline, a lower wage and a repeated run. **Exclude** Silent edits to the original ruleset or declarations of balance.

### P6-08 — Compare starting bedrooms, experiment C

- **Depends on** P6-03, P6-06. **Scope** Rotate starting room assignments across matched households while holding seats and strategies fixed. Summarise win rates, rent burden and surviving-game scores by original bedroom.
- **Rule and example** R01 offers four slots and costs $8, R04 offers two and costs $4 in the workbook. Later rent trades can alter burden.
- **Accept** Every player starts once in each bedroom per rotation block. Preserve R02 and R03 as distinct IDs. Report counts and separate unconditional wins from wins among surviving households.
- **Verify** `pytest -q -k bedroom_rotation` with one complete block, a later move and eviction. **Exclude** Adding compensating bedroom bonuses.

### P6-09 — Run mixed-policy tournaments, experiment D

- **Depends on** P5-04, P5-07, P6-08. **Scope** Expose a configured tournament command. Cross seat rotations with independent bedroom rotations and repeat matched seed blocks. Document the schedule.
- **Rule and example** A Worker plays the same three opponents from each original seat. The monthly first player still rotates according to the game rules.
- **Accept** Report by strategy and starting seat the games, wins, score distribution, victory margins, goal counts, ownership and room-control concentration. Compute margins for survivors, identify ties and distinguish adversarial runs. Define concentration and denominator for empty rooms.
- **Verify** `pytest -q -k mixed_tournament` with a balanced rotation and a hand-scored tie. **Exclude** Training agents and changing tie rules.

### P6-10 — Measure furnishing use, experiment E

- **Depends on** P4-12, P6-07. **Scope** Extend the approved sweep to typed furnishing cost and effect parameters. Track individual instances through opening hands, draws, trades, installation, removal and use.
- **Rule and example** Transferring installed F06 changes who receives the next payment. A retained copy generates no installed income.
- **Accept** Group by stable definition and variant. Show acquisition, play, retention time, transfers, effects, and win association conditional on acquisition. Include eligible but unused cards and flag holdings still in hand at termination.
- **Verify** `pytest -q -k furnishing_metrics` with a transferred PC, duplicate definitions and an unused item. **Exclude** Arbitrary code in card overrides and causal strength claims.

### P6-11 — Track both Opportunity sides, experiment F

- **Depends on** P4-12, P6-04. **Scope** Derive draw, retention, trade, goal and event frequencies per definition, with holding durations, owner changes and win associations.
- **Rule and example** Under D15, O08 may bank its goal or activate Payday. A scored card stays banked. A spent event may return via recycling and offer a fresh choice.
- **Accept** Distinguish separate acquisitions of the same instance, record each activation once, and separate unused final holdings from discards. Count goal intent only when explicitly logged. Group shared event names without collapsing goal IDs.
- **Verify** `pytest -q -k opportunity_metrics` with trading, activation, recycling and scoring. **Exclude** Inferring a secret intention from retention alone.

### P6-12 — Isolate trade categories, experiment G

- **Depends on** P3-07, P6-06. **Scope** Configure one-at-a-time removal of cash transfers, furnishing trades, rent redistribution, occupancy moves and amenity permissions. Record each experimental restriction.
- **Rule and example** A cash-disabled variant excludes a bundled card sale with cash while allowing an otherwise legal card swap. Bank wages still resolve.
- **Accept** Enforce the restriction in candidate generation and validation. Report matched survival switches, wins, trade counts and substitutions versus the full baseline. Separate applicable categories within a single bundle.
- **Verify** `pytest -q -k trade_ablation` with each restricted category, a mixed bundle and matched control. **Exclude** Modifying baseline board-game rules.

### P6-13 — Branch a saved negotiation and continue play

- **Depends on** P2-03, P3-07, P6-06, P6-09. **Scope** Fork a validated pending response point before commitment, submit an alternative legal response and continue via the same engine. Store parent game, event sequence, branch ID, response, replicate and continuation seed references.
- **Rule and example** Compare accepting and rejecting the identical pending offer. Only fully consented, revalidated terms can transfer assets.
- **Accept** The original continuation reproduces the suffix from saved stream state. Both branches share their prefix, preserve the parent and replay independently. Support repeated paired continuations. Compare survival, winner, points, cash, later offers, actions and room control. Explain how differing decisions can advance streams differently.
- **Verify** `pytest -q -k negotiation_branch` with a valid fork, an illegal mid-transaction fork and repeated matched continuations. **Exclude** Editing committed history and causal conclusions from one pair.

### P6-14 — Walk through one lease in Jupyter

- **Depends on** P6-01. **Scope** Add a single-game walkthrough notebook with editable scenario and seed inputs, turn order, public board and monthly progression.
- **Rule and example** The second round uses the same starting player and the following month rotates.
- **Accept and verify** Restart the kernel and run all cells twice with the same seed, checking identical outcomes and observable turn order. Change the seed and inspect the new manifest. **Exclude** Rule logic inside cells.

### P6-15 — Inspect the ledger in Jupyter

- **Depends on** P6-03, P6-04. **Scope** Add a ledger inspection notebook with game, sequence and transaction filters plus hash verification.
- **Rule and example** A proposed trade has no asset movement. Acceptance precedes commitment.
- **Accept and verify** Run all cells from a clean kernel on a saved deal. Trace the offer to its entries and compare before and after holdings. Check a rejection has no transfer. **Exclude** Mutating saved history.

### P6-16 — Explore negotiations in Jupyter

- **Depends on** P6-06, P6-12. **Scope** Add a negotiation analysis notebook with configurable mode, category and offer filters.
- **Rule and example** A counter replaces the old terms and carries its own party valuations.
- **Accept and verify** Run all cells on a matched block, reconcile one refusal and one counter with the ledger, and chart acceptance and survival with sample counts. **Exclude** Estimates for unlogged evaluations.

### P6-17 — Explore the household economy in Jupyter

- **Depends on** P6-05. **Scope** Add an economy notebook for cash, wages, Work actions, rent and shortfalls by seat and month.
- **Rule and example** A household shortfall can occur when one player has spare cash and another cannot meet their own share.
- **Accept and verify** Run all cells with an early eviction fixture. Reconcile one month to the settlement and check the chart ends at termination. **Exclude** Filling unplayed months with zeroes.

### P6-18 — Compare card effectiveness in Jupyter

- **Depends on** P6-10, P6-11. **Scope** Add a card analysis notebook with definition, side and variant filters plus use and retention plots.
- **Rule and example** O08 and O26 have separate goals and the same event name.
- **Accept and verify** Run all cells, select both IDs and reconcile event and goal totals separately. Show sample sizes and label associations. **Exclude** Automatic card repricing.

### P6-19 — Inspect tournaments in Jupyter

- **Depends on** P6-09. **Scope** Add a notebook for selecting policy lineups and comparing strategy, room, seat and survival results.
- **Rule and example** A household eviction yields four losses and zero winners.
- **Accept and verify** Run a complete small rotation block from a clean kernel. Reconcile total wins to surviving games and chart both win denominators. **Exclude** Policy implementation in cells.

### P6-20 — Explore sensitivity in Jupyter

- **Depends on** P6-07. **Scope** Add a notebook exposing the sweep configuration and matched replicate count, with survival and discretionary-action charts.
- **Rule and example** Less income per shift can change how often players work twice.
- **Accept and verify** Run all cells at two wages, change the grid and confirm effective ruleset hashes and matched counts in the new results. **Exclude** Hardcoded conclusions or game parameters in analysis code.

### P6-21 — Compare a decision fork in Jupyter

- **Depends on** P6-13. **Scope** Add a notebook to select a pending offer and compare repeated accept and reject continuations.
- **Rule and example** A final-turn deal can shift rent liability before settlement.
- **Accept and verify** Run all cells for a recorded decision. Check the shared prefix, diverging response, parent integrity and paired outcome chart. **Exclude** Reimplementing replay or claiming a single fork proves causality.

## Phase 7 — Performance after correctness

### P7-01 — Establish a reproducible local benchmark

- **Depends on** Phase 6 release checks passing. **Scope** Profile a fixed serial batch and record throughput, peak memory, output size and leading costs by logging level with environment details.
- **Rule and example** Detailed decision logging may cost more while producing the same winner and state.
- **Accept and verify** Run the documented benchmark twice locally. Compare committed histories and hashes, report measurement variation and identify a measured bottleneck. Keep timing outside game events. **Exclude** Code optimisation and hosted runners.

### P7-02 — Reduce one measured bottleneck

- **Depends on** P7-01. **Scope** Name one measured cost in the ticket before starting, such as state copying or event encoding. Change that operation alone.
- **Rule and example** A failed multi-asset trade still leaves the entire prior state intact after a copying change.
- **Accept and verify** Re-run the same serial benchmark and `pytest -q`. Require reproducible improvement on the selected metric and equivalent replay, isolation and deterministic outcomes at every logging level. **Exclude** Skipping checks, reducing required logs or unrelated optimisation.

### P7-03 — Run independent games across local processes

- **Depends on** P7-01, P6-02. **Scope** Add a worker-count option with isolated game state, per-game output paths, unchanged seed assignment and stable result ordering.
- **Rule and example** The same batch with one and four workers yields identical game histories even when the last game finishes first.
- **Accept** Match serial outcomes, ordered per-game ledgers and analytical rows. Identify a failed replicate without corrupting completed runs.
- **Verify** `pytest -q -k worker_equivalence` with one, two and four workers, then repeat the benchmark. **Exclude** Distributed scheduling, databases, GPU compute and cloud services.
