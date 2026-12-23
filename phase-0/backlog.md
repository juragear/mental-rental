# Mental Rental issue drafts for Phases 0–3

Each heading is a stand-alone draft issue. Attach the [review register](README.md), [contracts](architecture.md) and [effective ruleset](../data/rulesets/mental_rental_ruleset.json) when handing off. Issue IDs are local dependencies. All commands describe future checks. The lettered tickets extend a behavior after its base ticket. A ticket only enables capabilities covered by its direct tests. Keep unsupported operations explicit.

## Phase 0 — Source checks

### P0-01 — Check the machine edition against its source

- **Depends on** Workbook and new JSON. **Scope** Compare source hash, typed fields, IDs, room tags, event pairs and printed text by row and ID. Allow only recorded field revisions.
- **Rule and example** F16 is 2 slots in Furnishing cards F20 and 1 in D06. F06 is PC.
- **Accept** The current edition passes. Altering any other cost, omitting a side, duplicating an ID or adding a row outside the Excel count produces a precise diff.
- **Verify** `pytest -q -k source_parity`. Use temporary copies with an altered price, duplicate and out-of-range row. **Exclude** Rewriting Excel or inferring rules from text.

### P0-02 — Compare the original notebook with the current edition

- **Depends on** Access to Mental_Rental_Simulation.ipynb. **Scope** Read the notebook as data. List cells, imports, assumptions, random calls, effects and outputs with source locators.
- **Rule and example** Work starts at the configured wage. The workbook trial sets it to $7.
- **Accept** Map each prototype behavior to its rule or side, mark disagreements and distinguish actual logic from displayed output.
- **Verify** Manual review. Trace a Work turn, settlement and card path to specific cells or mark each missing. **Exclude** Executing untrusted cells or adopting notebook defaults.

## Phase 1 — Deterministic kernel

### P1-01 — Run the Python checks locally

- **Depends on** D01 architecture review and an isolated checkout. **Scope** Add minimal package metadata, development extras and local commands. Update shared guidance for the Python phase, ignore local environments, caches and run outputs.
- **Rule and example** A method including blanks and comments has a 60-line limit. Project code uses iterative traversal.
- **Accept** The package imports without notebook dependencies. Check formatted line spans and flag direct calls to self. Review indirect cycles in the changed call graph.
- **Verify** `pytest -q -k project_standards`. Check 60 and 61 lines, direct and indirect recursion fixtures. Run Ruff format check, Ruff lint, mypy and pytest. **Exclude** Changes to the Rust workflow, editor integrations or runtime gameplay.

### P1-02 — Load a versioned ruleset without losing identity

- **Depends on** P1-01, new JSON. **Scope** Parse the current format into typed definitions. Check IDs, unique keys, required sides, integer fields, tags, references and known revisions. Expose canonical hash and unsupported capabilities.
- **Rule and example** F06 and O06 are different cards. Each Opportunity has one goal and an event key.
- **Accept** Resolve both O08 and O26 to Payday. Reject dangling keys and unknown format versions. A field change changes the digest. Whitespace alone does not.
- **Verify** `pytest -q -k ruleset_loader`. Check altered manifests, duplicate keys, float money, broken references and stable hashes. **Exclude** Effect execution and use of Excel at runtime.

### P1-03 — Reproduce a named random stream

- **Depends on** P1-01, ADR 04. **Scope** Implement canonical serialization, stream labels, rejection sampling, ordered shuffles and serializable counters as specified in architecture.md.
- **Rule and example** Rooms, Furnishings, Opportunities and agent choices have separate streams.
- **Accept** Restoring the room cursor gives the same next result. An extra policy draw cannot change deck shuffles.
- **Verify** `pytest -q -k random_streams`. Golden vectors, range bounds, counter restore and two different PYTHONHASHSEED values. **Exclude** Dealing and agents.

### P1-04 — Reconstruct the opening household from a manifest

- **Depends on** P1-02, P1-03. **Scope** Create typed canonical state and setup facts including copy IDs, frozen seats, bedrooms, decks and opening deals. Keep decision counters separate from diagnostic log counts.
- **Rule and example** Rules 6–8 and D03. Four baseline players each have $6, six tokens, two cards from each deck and one bedroom.
- **Accept** Each deck retains 42 cards. Opening shares sum to $24. Repeated starts match. Copies of one definition have distinct IDs.
- **Verify** `pytest -q -k initial_household`. Check baseline counts, shuffled order, duplicate definitions, short setup stock and explicit scenario overrides. **Exclude** Turn resolution or assumptions about unknown sides.

### P1-05 — Accept or reject an intent atomically

- **Depends on** P1-04, ADR 03. **Scope** Freeze intent, validation result, typed operation, batch and reducer interfaces. Expose pure legal queries. Stage all operations before publishing and return stable errors.
- **Rule and example** An invalid Play never spends cash, consumes a card, advances a turn or changes randomness.
- **Accept** A synthetic batch with a failing second operation leaves all canonical bytes intact. A successful batch applies once and yields one commit record.
- **Verify** `pytest -q -k atomic_transition`. Check read-only queries, late failures, repeated transaction IDs and changed terms under a reused ID. **Exclude** Disk persistence, content handlers or policy choices.

### P1-06 — Rotate turns across two rounds and a settlement boundary

- **Depends on** P1-05. **Scope** Implement turn phases, decision windows, clockwise progression, turn facts reset, one primary and free-action timing. Use a scripted primary completion in tests.
- **Rule and example** Rules 9–10, 13 and 39. In a month starting B, use B C D A twice, then settle.
- **Accept** The next month starts C after a successful settlement. Reject double primaries, early turn ends and wrong-seat actions.
- **Verify** `pytest -q -k turn_order`. Check 8 turns in the baseline month, monthly rotation and immutable original tie order. **Exclude** Rent arithmetic and real card handling.

### P1-07 — Credit one Work action

- **Depends on** P1-06. **Scope** Register Work and credit the configured wage once through a bank movement.
- **Rule and example** Rules 10–11 and 38. Zero loose tokens never block Work.
- **Accept** A player starting at $6 earns $7 to reach $13. A second Work in that turn fails without credit.
- **Verify** `pytest -q -k work_wage`. Vary wage in a test fixture and check zero tokens, source and action consumption. **Exclude** Amenity or event bonuses.

### P1-08 — Draw one card or recycle the matching pile

- **Depends on** P1-06, P1-03. **Scope** Implement top-card Draw from the selected deck and controlled recycling. Respect excluded zones.
- **Rule and example** Rules 12, 24, 30 and D04/D15. An empty discard and empty deck bar that Draw.
- **Accept** The drawn instance enters only the actor’s hand. A spent event drawn again offers a fresh choice. Held, banked, active and resolving cards stay out.
- **Verify** `pytest -q -k draw_recycle`. Test either deck, depleted piles, exhaustion, fixed seed, no duplicated instances and Work fallback. **Exclude** Inspection, bonus draws and policy access to hidden card IDs.

### P1-09 — Install one furnishing and derive control

- **Depends on** P1-06. **Scope** Validate held card, price, tags, room, sleeping residents, owner token and available space. Apply the move and derive unique slot leader.
- **Rule and example** Rules 17–20 and D06. F14 costs $3 and fills two R05 slots.
- **Accept** The installer loses $3 and reserves one token. Two owned slots outrank a rival’s one. A tie has no controller.
- **Verify** `pytest -q -k single_install`. Test overfill, wrong room, absent consent, insufficient money or tokens, slot ties and empty rooms. **Exclude** Full-room replacement, multiple installs and triggered effects.

### P1-09a — Make space during a legal installation

- **Depends on** P1-09. **Scope** Add validated owner returns, controller-authorised rival replacement and full communal monopoly challenge. Check resident consent and final sleepers before committing.
- **Rule and example** Rules 21–22 and D06–D07. Challenging a full R05 monopoly to place F11 costs $1 plus the configured $2.
- **Accept** Return the displaced card and claim together. A tied room cannot be challenged. If installation fails, nothing is displaced or charged.
- **Verify** `pytest -q -k room_replacement`. Exercise tied, controlled, monopolised and occupied rooms, payment failure and unneeded returns. **Exclude** Free-standing eviction of an item or multi-install triggers.

### P1-10 — Reclaim one owned item on a turn

- **Depends on** P1-09. **Scope** Return an installed instance to its owner’s hand and release its token. Remember the voluntary reclaim for that turn.
- **Rule and example** Rules 19 and 23. A reclaim is free and a later reinstall must be paid.
- **Accept** Reclaim works at the token cap, retains the primary and immediately updates control. Refuse a second reclaim or loss of a required bed without accommodation.
- **Verify** `pytest -q -k voluntary_reclaim`. Test once per turn, failure rollback, occupied support and paid reinstall. **Exclude** Bank sale, relocation or negotiated returns.

### P1-11 — Settle a month against individual rent shares

- **Depends on** P1-06, P1-07. **Scope** After both rounds, process passive-income hook, simultaneous capped collection, strike, eligible settlement window and expiry hook in order.
- **Rule and example** Rules 31–32 and D11. With shares 8/6/6/4 and $6 each, the household pays $22 despite having $24.
- **Accept** An unpaid month adds exactly one strike even with two shortfalls. No debt carries. A later full payment preserves strikes. No trades during settlement.
- **Verify** `pytest -q -k monthly_rent`. Check the example, multiple shortages, surplus, zero share and full payment. Test hook order with synthetic operations. **Exclude** Specific passive effects, goal predicates and final ranking.

### P1-12 — End a lease and return one winner or collective defeat

- **Depends on** P1-11, P1-09. **Scope** Derive banked goal VP plus owned installed décor and order survivors by points, cash, owned slots and frozen original seat. Stop further game intents.
- **Rule and example** Rules 5 and 31–33. A third strike defeats everyone even in month twelve. An underpaid final month below the limit can survive.
- **Accept** A surviving fixture finishes 96 primary turns and has exactly one winner. An early eviction produces none.
- **Verify** `pytest -q -k lease_outcome`. Test each tie stage, transferred décor, final strike priority and terminal rejection. **Exclude** Policy tuning or deciding whether scoring is balanced.

### P1-13 — Check conservation after each atomic change

- **Depends on** P1-05, P1-08, P1-09, P1-12. **Scope** Validate unique zones and owner references, cash, claims, room fit, sleeping places, share total, expired effects and terminal status. Enable in scripted traces and replay.
- **Rule and example** Every installed card reserves one claim, regardless of slots. A banked card never shares a zone.
- **Accept** Identify the first violated rule and entity. Reject a faulty staged batch before publication.
- **Verify** `pytest -q -k invariants`. Generate valid action prefixes and inject missing or duplicated cards, overspending, bad occupancy, stale access and changed total rent. **Exclude** Performance tuning or autonomous strategy.

## Phase 2 — Ledger and replay

### P2-01 — Append verifiable JSONL game history

- **Depends on** P1-05, P1-13. **Scope** Implement the v1 envelope, setup facts, typed payloads, visibility, commit-once protocol, sequence/hash chain and closure check. Coordinate per-game write failure handling.
- **Rule and example** A declined or rejected action can be logged without spending cash. A single batch represents a paid installation.
- **Accept** The prior state is recoverable on a failed write. Reject competing writes to one game, detect a truncated tail and never append after unverified damage.
- **Verify** `pytest -q -k canonical_ledger`. Check deterministic byte order, duplicate commits, no-op hashes, malformed records and interrupted writes. **Exclude** Notebooks and utility calculation.

### P2-02 — Replay any verified prefix without invoking agents

- **Depends on** P2-01. **Scope** Fold committed operations from initialization through an inclusive sequence. Verify schema, continuity, identity, hashes and terminal metadata.
- **Rule and example** A rejected second Work leaves cash equal to the previous committed balance.
- **Accept** Reconstruct every prefix in a small fixture and the final state in a full lease with no snapshots. Report the first corrupt sequence.
- **Verify** `pytest -q -k ledger_replay`. Check altered amounts, gaps, duplicate lines, truncation and replay with RNG calls disabled. **Exclude** Recovery from a different ruleset or changing history.

### P2-03 — Resume from a validated snapshot

- **Depends on** P2-02. **Scope** Cache canonical state and continuation cursors keyed to ledger sequence, state hash and game. Validate against the prefix before using it.
- **Rule and example** The next recycle after restoration must draw exactly the original instance.
- **Accept** A saved decision boundary resumes to the identical suffix. Reject mismatched game, version or stale cache and allow replay from the ledger instead.
- **Verify** `pytest -q -k snapshot_resume`. Restore before a shuffle, after an offer once available, and at terminal state. Compare next choice and hashes. **Exclude** Alternative continuations or persistent databases.

## Phase 3 — Negotiation

### P3-01 — Open a structured, private offer

- **Depends on** P1-06, P2-01. **Scope** Define immutable offers and terms from architecture.md. Validate active initiator, participant set, disclosed references and current window. Store proposal only.
- **Rule and example** Rules 13–16 and D05. P1 offers held F11 to P4 for $2 before taking a primary.
- **Accept** Ownership and cash stay intact. No inactive initiation, settlement offer, binding future promise or offer excluding the active seat.
- **Verify** `pytest -q -k offer_open`. Test pre/post windows, undisclosed card requests, hidden disclosure and forbidden VP terms. **Exclude** Pricing or asset mutation.

### P3-02 — Collect fresh consent for a counteroffer

- **Depends on** P3-01. **Scope** Implement accept, decline, counter, withdraw, active close and revision-specific consent. Persist the pending state for replay.
- **Rule and example** A $1 counter to $2 makes every prior signature obsolete. The proposer signs the new digest.
- **Accept** Require all affected parties on the current revision. Decline and withdrawal close without transfer. A stale acceptance cannot reach commitment.
- **Verify** `pytest -q -k offer_consent`. Test a third party, duplicate responses, a changed participant set and partial-ledger restoration. **Exclude** Automatic acceptance or effects.

### P3-03 — Commit a simultaneous cash and hand-card bundle

- **Depends on** P3-02, P1-13. **Scope** Revalidate all terms immediately before commit. Check starting cash, private ownership, unique legs, actual net change and unanimous consent. Emit all movements together.
- **Rule and example** D05. A $2 payment for F11 changes $6/$6 to $8/$4. The card stays in hand.
- **Accept** Complete a three-party bundle atomically. Reject stale ownership, duplicate card legs, unsupported kinds, unaffordable gross outflow, repeated commit and net-zero swaps.
- **Verify** `pytest -q -k cash_card_trade`. Test the opening sale versus refusal, two-deck swaps without cash, an invalid last leg and settlement consequences. **Exclude** Installation, loans or enforceable promises.

### P3-04 — Transfer installed items at the token limit

- **Depends on** P3-03, P1-09. **Scope** Change ownership in place and calculate claims and control on the final bundle. Keep sleeping rights in place.
- **Rule and example** Rules 15, 19, 20 and 38. Two fully committed owners can swap one installation each.
- **Accept** Both remain at their cap after the swap. An extra incoming item with no free token invalidates all legs.
- **Verify** `pytest -q -k installed_trade`. Test occupied bed sale, equal swaps, control change, insufficient claims and double transfer. **Exclude** Moving furniture or installing a hand card.

### P3-05 — Change occupancy and rent by agreement

- **Depends on** P3-03, P1-11. **Scope** Apply a complete set of affected rent shares and sleeping assignments atomically. Require consent of movers, sharing residents and everyone with changed obligations.
- **Rule and example** Rules 18–19 and 37. R01 has a second bed. A move alone leaves the original shares in place.
- **Accept** Sharing works with consent. Zero shares are legal when the sum stays $24. Reject homeless residents, insufficient beds, missing consent or a changed total.
- **Verify** `pytest -q -k housing_bundle`. Test vacancies, bedroom swaps, simultaneous rehousing, refusal and independent share changes. **Exclude** New bed card effects and automatic repricing.

### P3-06 — Grant and expire access for the current turn

- **Depends on** P3-04, P1-10. **Scope** Bind permission to a player and installed item. Link any access payment to the same grant. Expire at removal or turn end.
- **Rule and example** Rules 14, 28 and D10. A grant for F17 survives an in-place sale but never transfers F06 owner income.
- **Accept** One use consumes the amenity allowance. The same grant cannot be reused next turn.
- **Verify** `pytest -q -k turn_permission`. Test payment, sale, move, removal, expiry and owner-only income exclusion. **Exclude** Computing Work bonuses or goal points.

### P3-07 — Stop a scripted negotiation under finite search limits

- **Depends on** P3-02, P3-03, P3-04, P3-05, P3-06. **Scope** Run an iterative offer loop with configured attempts, counters, candidates, bundle size and participant limits. Serialize remaining budgets and stop reasons.
- **Rule and example** Only the active seat starts talks. Search limits belong to simulation config.
- **Accept** Repeated rejection or countering always ends. Zero attempts bypasses search. A valid agreement preserves the actor’s remaining primary.
- **Verify** `pytest -q -k negotiation_limits`. Use endless scripted counters, oversized bundles, zero budgets, resumed partial talks and a successful non-cash exchange. **Exclude** Agent utility and physical rule limits.
