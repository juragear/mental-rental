# Mental Rental simulation design review

**Phase 0 for Will and Eddy · Playtest 0.1**  
Review draft. The [machine-readable ruleset](../data/rulesets/mental_rental_ruleset.json) is a new experimental revision derived from the workbook. The Python package, schemas, experiments and issue IDs below are proposals. The local folder contains design material outside a Git checkout. All tickets are drafts.

## The first experiment worth running

Give the R01 and R04 residents their opening $6. One owes $8 and the other $4. If neither works or spends, the household has enough money in aggregate, but the master bedroom is $2 short. Settlement collects from individuals. The unused $2 in the small room cannot prevent that shortfall without a deal.

Try this on R01’s last turn of the month, with everyone else already able to pay, and an available draw. Give R01 a held furnishing that R04 wants. Compare selling it for $2 before drawing, working instead, and getting a refusal followed by drawing. With the sale both pay in full and R01 keeps the Draw. With Work both pay in full and R01 keeps the furnishing. With refusal and Draw the household takes a strike. Use the same starting position and record the alternatives each side values. This is an experimental fixture based on Rules 10, 13–16 and 31, excluding other income and modifiers. It exercises a trade worth an action without inventing a new component.

**First design question** — When can the two residents both prefer a negotiated deal over a safe Work turn, and who gets the competitive advantage later? Compare the same position over many matched continuations. Track refusal, the saved action, rent paid, strikes and the final points gap separately.

## Review pack

- [Architecture, canonical state, ledger and negotiation](architecture.md) includes the proposed decision records, transaction boundaries, replay rules and one worked trade.
- [Coverage matrix](coverage.md) lists every printed furnishing, goal and event. The proposed handler names are design notes.
- [Source checks, kernel, replay and negotiation tickets](backlog.md) cover Phases 0–3.
- [Card and effect tickets](effects-backlog.md) cover Phase 4.
- [Agent, experiment and performance tickets](experiments-backlog.md) cover Phases 5–7.

## Source audit

| Evidence | What it establishes | Constraint on this review |
| --- | --- | --- |
| [Repository at cff167b](https://github.com/juragear/mental-rental/tree/cff167b031e57885b32eb40fcd800c698a1a968c1d114194d06a30dba5551a7b) | Only branch found was main. Read all 13 tracked files. | The repository documents the previous one-month Rust/Godot direction. The supplied brief sets Python and twelve months as the current research target. Preserve the earlier files. |
| Local [workbook](../Mental_Rental.xlsx) | Playtest 0.1, SHA-256 `acfc82d3f500e6e02fb6b6fa8526beeec4d299e029694c23f2198f754d1436c9`. Local root had only this workbook at intake, with no .git directory. | Human design evidence. The machine edition has its own version and [canonical hash](architecture.md#data-and-package-boundaries). |
| [New JSON draft](../data/rulesets/mental_rental_ruleset.json) | The original was absent. Will requested a new file from scratch. Version `0.1.1-experiment.1` is an assigned review version, with the workbook hash and source rows. | Checked against the workbook. The only printed numeric change is F16 slots from 2 to 1. No parity claim for the old JSON. |
| `Mental_Rental_Simulation.ipynb` | Missing from the project, accessible filename searches and the GitHub tree. | No conclusions about prototype behavior or test coverage. Inspect cells, dependencies, embedded constants, outputs and seed handling when received. Notebook discrepancies belong in the audit, never as automatic rule overrides. |

### All tracked files

| Paths | Findings |
| --- | --- |
| [AGENTS.md](https://github.com/juragear/mental-rental/blob/cff167b/AGENTS.md), CLAUDE.md, [README.md](https://github.com/juragear/mental-rental/blob/cff167b/README.md) | Claude imports the same instructions. Retain one issue per branch, worktrees, Will and Eddy’s review, seed recording, explicit errors, visibility boundaries, ≤60 physical lines after formatting including blanks/comments, and review for direct and indirect recursion. Update the active milestone and add Python checks after approval. The older free-time/chores proposal has no counterpart in this workbook. |
| Cargo.toml, Cargo.lock, rust-toolchain.toml, engine/Cargo.toml, engine/src/lib.rs | Stable Rust, 2024 edition, one dependency-free library with a doc comment and unsafe-code prohibition. No implemented gameplay or tests. |
| godot/project.godot, godot/main.tscn | Godot 4.8 compatibility rendering and a centered title. No simulation interface. |
| .github/workflows/checks.yml, .github/ISSUE_TEMPLATE/prototype-task.md, .gitignore | Main pushes and PRs run Rust formatting, Clippy and tests on Ubuntu from the triggering commit archive. Template asks for behavior, scope, acceptance and verification. Ignore rules omit Python caches, environments, notebook checkpoints and run outputs. |

Static inspection and workbook checks only. Rust and Godot are outside the phase and there is no Python suite to run. Keep the workbook safe when a checkout is prepared in a separate directory. Confirm which sources can be included before moving design files into the public repository.

### Workbook verification

Read the five sheets, including all 22 formulas and saved values. Independent arithmetic and inventory checks matched the cached results. No workbook edits or Excel recalculation were needed.

| Source | Findings |
| --- | --- |
| Config B5:B14 | 12 months, 4 players, 2 rounds, $7 wage, $6 starting cash, 6 tokens, 2 starting cards from each deck, 3 strikes, $2 challenge surcharge. These include trial settings. |
| Config B15:B28 | $24 monthly rent, $28 for one shift each, $4 left before spending. 96 household actions over a surviving lease. In the no-spending, no-bonus, full-payment case with frictionless pooling, round up (($24 × 12) − $24) / $7 to **38 shifts**, leaving 58 actions. This is a conditional bound. The four check cells report OK, COVERED, OK, OK. B26 tests everyone working both rounds. |
| Room tiles A5:J13 | R01–R04 have 4/3/3/2 slots, 2/1/1/1 beds, rent $8/$6/$6/$4. With the printed individual shares and no trades or bonuses, they need 13/10/10/6 shifts respectively, or **39** total. R05–R09 contribute 15 communal slots and zero rent. 27 total slots, 24 total claims. Count occupied slots separately from claimed items. |
| Rules A5:D45 | 6 Working, 27 Trial, 3 Guardrail, 5 Watch. Treat Watch rows as observations to measure. Keep source status separate from code coverage. |
| Furnishing cards A5:I54 | F01–F50 unique, one copy per row. 25 décor and 25 amenities. Placement costs, slots, tags, timing and effect text are present. |
| Opportunity cards A5:H54 | O01–O50 unique. 39 settlement conditions including the two after-rent checks and 11 on-turn conditions. 25 distinct event tuples, each repeated exactly twice with the same price, duration and text. 44 immediate and 6 month-end sides. |

The audit formulas use fixed row bounds and expected counts. A future row 55 can escape a count. Whole-number input validations and aggregate counts alone cannot detect duplicate IDs, invalid room tags, missing effects or all contradictory rules. Validate actual records and compare editions by ID and side.

## Rules audit and applied decisions

Will authorised fixes in the new JSON. The revisions below apply to **0.1.1-experiment.1** and are ready to test. They have no effect on the original workbook. The printed rules retain their source status. The machine fields and named rulings specify this experiment.

**F16 is the only card with a changed printed number.** In R05, the original two-slot Meal prep station leaves one free slot. Its advertised two-item installation needs at least two slots while the station remains in use. Under D06 a one-slot station, F11 and F12 fill the three slots exactly. Paying for both items and using two free claims still matter. The station now also qualifies for F47, F48 and O39, contributes one fewer slot towards control and no longer counts for O40. Compare these effects when testing its strength.

| Decision | Rules rows | Ambiguity or conflict | Applied interpretation |
| --- | --- | --- | --- |
| D03 · Tie order and opening hands | 6, 7, 33 | Which seat anchors the original tie order and in what order are starting cards dealt? | Deal clockwise from the randomly selected original first player, one per seat per pass, Furnishings first. Freeze this initial seat order for ties. |
| D04 · Fixed draws and inspections | 11, 12, 27, 35, 39 | When stock is short, how do fixed single-recipient draws differ from inspections and promised multi-recipient draws? | Recycle eligible discards first. Fixed draws require the full quantity. Inspections may be short if the required keep is possible. A direct discard pickup requires a visible card. |
| D05 · Affordability and disclosure | 13, 14, 15, 37, 42 | Can outgoing cash use incoming funds, can unseen cards be sold, who sees a proposal and what qualifies as a real change? | Validate outgoing cash before incoming transfers and ownership tokens on the final layout. Reveal offered cards to all parties before consent. Keep proposals among participants. Reject net-zero exchanges. |
| D06 · Kitchen and room consent | 18, 21, 22, 17, 36 | When are fit and replacement checked for a bundle such as F16 in R05, and who approves work in an occupied living room? | Use final slot occupancy, one replacement per initially full room and consent from all sleepers. Keep the enabling amenity installed. Reduce Meal prep station to one slot so a legal two-item install fits in R05. |
| D07 · Reclaim and sale | 23, 21, 38, 11, 37 | Can a bank sale occur, which returns count against voluntary reclaim and how many negotiated returns may be bundled? | Sales require another player. Negotiated returns can only free necessary space within the installation and do not spend a separate voluntary reclaim. |
| D08 · Banking and turn history | 24, 25 | Is banking optional, how are multiple eligible goals chosen and how do O31, O34 and O48 count assets and earlier turn facts? | Banking is optional at the immediate window. Hold a goal before the completing transaction. Same-turn evidence may predate that transaction. O31 accepts held and installed furnishings in one sale. Link O34 to a paid grant consumed this turn. |
| D09 · Contributor floor and F30 | 26, 34, 28, 35, 27 | Can solo costs reach zero, when is an event paid for F30 and what if its bonus draw cannot occur? | A solo event can reach zero. A shared event costs at least one dollar per contributor. F30 requires positive final cost. Reserve any selected required bonus before paying. |
| D10 · Permissions and bottom order | 36, 28, 35, 30 | How do sale and relocation affect grants, when is the allowance used and who orders the inspected remainder? | Turn access follows the installed item through moves and sales and ends on removal or turn end. Consume the amenity allowance on use. The inspector orders the remainder. |
| D11 · End of the lease | 31, 25, 32, 33 | Confirm the trial scoring and settlement order including a last-month shortfall below the strike limit. | Apply the workbook trial settlement and scoring. The last underpaid month may survive below the strike threshold, with no settlement goals that month. |
| D15 · Recycling and zero yields | 24, 12, 30, 27 | Can a recycled event later score its goal, where do exchanged cards go and can Odd jobs yield zero with no qualifying rooms? | A spent event gets a fresh choice when drawn again. Banked cards never recycle. Reserve the replacement before discarding to the matching pile. Odd jobs requires an eligible room. |
| D16 · Counting and O29 | 25 | Does O29 require the same bedroom and do numeric conditions without explicit thresholds mean exactly or at least the printed number? | O29 requires both types in one bedroom. Numeric goals use at least the printed count unless explicitly exact. |

## Approval and deferred decisions

| ID | Decision for Will and Eddy | When needed |
| --- | --- | --- |
| D01 | Review the Python architecture and early ticket boundaries under the current brief. Update shared instructions when beginning the Python package. Keep the older scaffolds. | Before engine implementation. Local checks can run without new Actions jobs. |
| D02 | Confirm the experimental version to use for published comparisons. Decide what source material may enter the public repository. The PC is F06, while the brief’s F006 is illustrative. Review the missing prototype as evidence when available. | Before labelling a baseline or publishing. Missing notebook blocks only the prototype comparison. |
| D12 | Approve the first reduced-deck population for exploratory results. A fixture lists included IDs and excluded cards. A full run requires every included side to have tested handlers. | Before interpreting reduced runs. Full coverage is a release check for the complete deck. |
| D13 | Rules 40–45 raise deliberate spending before rent, repeated swaps, last-turn advantage, Overtime and PC income. Measure how often these change outcomes before changing rules further. | After matched experiments. |
| D14 | Choose search budgets, policy weights, sample sizes and representative performance workload in versioned experiment files. | Before calibration and profiling, respectively. |

## Delivery order and handoff

| Phase | End condition | Parallel work after interfaces land |
| --- | --- | --- |
| 0 · Evidence | Cross-check Excel and JSON, identify the missing notebook and review the architecture. | Will and Eddy own rule rulings. Draft IDs below are local references. |
| 1 · Kernel | Approved small fixture plays through settlement, early eviction and a tied final score with invariants after every commit. | Codex takes state and legality. Claude can prepare independent fixture checks after the loader contract lands. |
| 2 · History | JSONL alone reproduces all committed states and a restored decision boundary continues deterministically. | Freeze the event envelope in Phase 1. Replay and projection tickets can then use independent fixtures. |
| 3 · Negotiation | Run the R01/R04 case, a counter, a refusal, a stale consent and a simultaneous transfer at the token cap. | After the offer contract, split pure validation from scripted protocol tests. |
| 4 · Effects | Each playable side maps to a tested handler. Full baseline requires the coverage gate. | Split goal predicates and event handlers by ticket after trigger and consent contracts merge. Assign one owner to registry edits. |
| 5 · Agents | Four restricted observations produce explainable legal decisions including independent offer valuations. | Begin visibility tests once the observation contract exists. Integrate complete policies against the supported fixture. |
| 6 · Research release | Four agents finish a twelve-month survivor and an eviction case, rerun identically, replay and branch, batch from CLI and inspect results in notebooks. Report all excluded rules and populations. | Split CLI runner and analytical projections after the ledger and manifest schemas freeze. Run A before broader sweeps. |
| 7 · Performance | Profile first. A faster runner must reproduce per-game outputs across worker counts. | Defer until correctness and workload are established. |

Use separate branches and worktrees per ticket, agree the merge base for shared interfaces and hand off issue ID, branch or commit, behavior, verification and unresolved decisions. Run proposed Python checks locally to avoid adding Actions usage. Keep long runs and private ledgers local. No engine, public issues or remote changes are part of this review.

**First ticket after review** — P0-01, turn the source comparison into a repeatable check by ID and card side. P1-01 can establish local checks independently after D01.
