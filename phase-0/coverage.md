# Card implementation coverage

[Edition 0.1.1-experiment.1](../data/rulesets/mental_rental_ruleset.json) · [Effect tickets](effects-backlog.md) · [Rulings](README.md#rules-audit-and-applied-decisions)

**U means unsupported in the Python engine.** All 150 sides have structured data. Zero have an executable handler in the audited repository. This matrix pairs each side with its intended direct test ticket. A ticket ID alone never certifies support.

| Capability | Data present | Executable and directly tested | Remaining |
| --- | ---: | ---: | ---: |
| Furnishings | 50 | 0 | 50 |
| Opportunity goals | 50 | 0 | 50 |
| Opportunity event sides | 50 | 0 | 50 |
| Total | 150 | 0 | 150 |

### Rule and effect status

| Dimension | Current evidence | Release check |
| --- | --- | --- |
| Implemented rules | No Python rules. 41 rows of design evidence including 5 Watch items. | Cover setup and progression, legal actions, housing, settlement, outcome and invariants in P1, history in P2 and deals in P3. Track execution by rule key and test. |
| Implemented card effects | No Python handlers or direct tests. | P4-01 validates typed operations. P4-12 requires an executable handler and passing test per definition and side. |
| Unsupported mechanics | All gameplay pending. An unknown operation or invalid reference must fail with the rule, ID and side. | Reject unsupported full runs before setup. Record all exclusions on a reduced fixture. |
| Experimental | Workbook Trial and Guardrail rows, the new machine interpretations and the F16 slot revision. | Version the rules and report experimental status independently of execution. |
| Unresolved | Legacy notebook parity, approval of the experimental baseline and reduced decks, and balance risks D13–14. | Keep provisional assumptions in the run manifest. Any newly discovered unresolved semantics block the affected operation. |

### Dispatch and tests

Use three separate namespaces for furnishing effects, event effects and goal predicates. Dispatch the typed operation with its specific parameters and timing. For example, a Work bonus on F17 requires access and consumes the allowance. The bonus on O04 is public and expires after settlement. Only the latter shares the same event key as O47. Enforce the applicable global constraints, including consent and funding, for every handler. Test a valid resolution and a boundary or invalid case by ID. Check resulting ledger and state, including rejection rollback.

## Furnishings

The middle column gives installation price, slots and lease-end points. Each item reserves one token. Workbook row is the numeric suffix plus four.

| ID | Item | Timing | Cost / slots / VP | Rooms | Operation | Status and test |
| --- | --- | --- | --- | --- | --- | --- |
| F01 | Monstera | Lease end | $1 / 1 / 1 | R01, R02, R03, R04 | `score_installed_decor` | U · P4-02 |
| F02 | Reading lamp | Lease end | $2 / 1 / 2 | R01, R02, R03, R04 | `score_installed_decor` | U · P4-02 |
| F03 | Art print | Lease end | $3 / 1 / 2 | R01, R02, R03, R04 | `score_installed_decor` | U · P4-02 |
| F04 | Woven rug | Lease end | $3 / 2 / 3 | R01, R02, R03, R04 | `score_installed_decor` | U · P4-02 |
| F05 | Vintage dresser | Lease end | $5 / 2 / 4 | R01, R02, R03, R04 | `score_installed_decor` | U · P4-02 |
| F06 | PC | Rent | $4 / 2 / 0 | R01, R02, R03, R04 | `income` | U · P4-03 |
| F07 | Bookshelf | Draw | $3 / 1 / 0 | R01, R02, R03, R04 | `inspect_keep` | U · P4-05 |
| F08 | Double bed | Space | $3 / 2 / 0 | R02, R03 | `add_beds` | U · P4-03a |
| F09 | Writing desk | Work | $3 / 1 / 0 | R01, R02, R03, R04 | `exchange` | U · P4-04a |
| F10 | Bedside safe | Play | $2 / 1 / 0 | R01, R02, R03, R04 | `discount` | U · P4-06 |
| F11 | Herb pots | Lease end | $1 / 1 / 1 | R05 | `score_installed_decor` | U · P4-02 |
| F12 | Copper pans | Lease end | $2 / 1 / 2 | R05 | `score_installed_decor` | U · P4-02 |
| F13 | Tile mural | Lease end | $3 / 1 / 2 | R05 | `score_installed_decor` | U · P4-02 |
| F14 | Breakfast bar | Lease end | $3 / 2 / 3 | R05 | `score_installed_decor` | U · P4-02 |
| F15 | Oak table | Lease end | $5 / 2 / 4 | R05 | `score_installed_decor` | U · P4-02 |
| F16 | Meal prep station | Play | $4 / 1 (D06) / 0 | R05 | `install_bundle` | U · P4-06a |
| F17 | Coffee maker | Work | $3 / 1 / 0 | R05 | `work_bonus` | U · P4-04 |
| F18 | Pantry | Draw | $3 / 1 / 0 | R05 | `inspect_keep` | U · P4-05 |
| F19 | Recipe file | Draw | $2 / 1 / 0 | R05 | `peek_choose_deck` | U · P4-05a |
| F20 | Freezer | Play | $4 / 2 / 0 | R05 | `discount` | U · P4-06 |
| F21 | Framed poster | Lease end | $1 / 1 / 1 | R06 | `score_installed_decor` | U · P4-02 |
| F22 | Floor lamp | Lease end | $2 / 1 / 2 | R06 | `score_installed_decor` | U · P4-02 |
| F23 | Record wall | Lease end | $3 / 1 / 2 | R06 | `score_installed_decor` | U · P4-02 |
| F24 | Plush sofa | Lease end | $3 / 2 / 3 | R06 | `score_installed_decor` | U · P4-02 |
| F25 | Wall tapestry | Lease end | $5 / 2 / 4 | R06 | `score_installed_decor` | U · P4-02 |
| F26 | Sofa bed | Space | $4 / 2 / 0 | R06 | `add_beds` | U · P4-03a |
| F27 | Projector | Play | $3 / 2 / 0 | R06 | `discount` | U · P4-06 |
| F28 | Games console | Draw | $3 / 1 / 0 | R06 | `exchange` | U · P4-05b |
| F29 | Noticeboard | Draw | $2 / 1 / 0 | R06 | `exchange` | U · P4-05b |
| F30 | Sound system | Play | $4 / 2 / 0 | R06 | `draw` | U · P4-06d |
| F31 | Enamel sign | Lease end | $1 / 1 / 1 | R09 | `score_installed_decor` | U · P4-02 |
| F32 | Tool display | Lease end | $2 / 1 / 2 | R09 | `score_installed_decor` | U · P4-02 |
| F33 | Neon sign | Lease end | $3 / 1 / 2 | R09 | `score_installed_decor` | U · P4-02 |
| F34 | Vintage bike | Lease end | $3 / 2 / 3 | R09 | `score_installed_decor` | U · P4-02 |
| F35 | Surfboard rack | Lease end | $5 / 2 / 4 | R09 | `score_installed_decor` | U · P4-02 |
| F36 | Workbench | Play | $5 / 2 / 0 | R09 | `install_bundle` | U · P4-06a |
| F37 | Moving trolley | Play | $3 / 1 / 0 | R09 | `relocate` | U · P4-06b |
| F38 | Storage rack | Play | $2 / 1 / 0 | R09 | `reclaim` | U · P4-06c |
| F39 | Repair bench | Draw | $4 / 2 / 0 | R09 | `take_discard` | U · P4-05c |
| F40 | Folding cart | Play | $3 / 1 / 0 | R09 | `install_and_move` | U · P4-06b |
| F41 | Orchid | Lease end | $1 / 1 / 1 | R07, R08 | `score_installed_decor` | U · P4-02 |
| F42 | Linen set | Lease end | $2 / 1 / 2 | R07, R08 | `score_installed_decor` | U · P4-02 |
| F43 | Round mirror | Lease end | $3 / 1 / 2 | R07, R08 | `score_installed_decor` | U · P4-02 |
| F44 | Vanity unit | Lease end | $3 / 2 / 3 | R07, R08 | `score_installed_decor` | U · P4-02 |
| F45 | Mosaic panel | Lease end | $5 / 2 / 4 | R07, R08 | `score_installed_decor` | U · P4-02 |
| F46 | Washing machine | Work | $3 / 2 / 0 | R08 | `exchange` | U · P4-04a |
| F47 | Steam iron | Play | $2 / 1 / 0 | R08 | `discount` | U · P4-06 |
| F48 | Drying rack | Draw | $3 / 1 / 0 | R08 | `inspect_keep` | U · P4-05 |
| F49 | Bathroom cabinet | Draw | $3 / 1 / 0 | R07 | `inspect_keep` | U · P4-05 |
| F50 | Barber chair | Work | $4 / 2 / 0 | R07 | `pay_draw` | U · P4-04b |

## Opportunity sides

“Rent” denotes the fully paid settlement window. “Turn” denotes the holder’s triggering transaction on their own turn. A goal is banked for free. The event fee is the printed Play price before any applicable adjustments. “Now” resolves immediately. “Month” persists through settlement unless its specific early expiry applies. Each row represents one physical card.

| ID | Goal | VP and window | Predicate | Goal status and test | Event, cost and duration | Operation | Event status and test |
| --- | --- | --- | --- | --- | --- | --- | --- |
| O01 | Room to move / kitchen | 3 · rent | `control_room` | U · P4-11a | Moving day · $3 · now | `relocate` | U · P4-09c |
| O02 | Room to move / living room | 3 · rent | `control_room` | U · P4-11a | Garage sale · $2 · now | `draw_and_give` | U · P4-08a |
| O03 | Room to move / bathroom | 3 · rent | `control_room` | U · P4-11a | House party · $4 · now | `draw_per_contributor` | U · P4-08 |
| O04 | Room to move / laundry | 3 · rent | `control_room` | U · P4-11a | Overtime · $0 · month | `work_bonus` | U · P4-10 |
| O05 | Room to move / garage | 3 · rent | `control_room` | U · P4-11a | Flatpack weekend · $2 · now | `install_bundle` | U · P4-09 |
| O06 | Finishing touches / kitchen | 2 · rent | `own_item_in_room` | U · P4-11b | Spring clean · $0 · now | `reclaim` | U · P4-09b |
| O07 | Finishing touches / living room | 2 · rent | `own_item_in_room` | U · P4-11b | Clearance sale · $1 · month | `discount` | U · P4-10 |
| O08 | Finishing touches / bathroom | 2 · rent | `own_item_in_room` | U · P4-11b | Payday · $0 · now | `income` | U · P4-07 |
| O09 | Finishing touches / laundry | 2 · rent | `own_item_in_room` | U · P4-11b | Swap meet · $1 · now | `group_exchange` | U · P4-08b |
| O10 | Finishing touches / garage | 2 · rent | `own_item_in_room` | U · P4-11b | Delivery van · $2 · now | `draw_keep_offer` | U · P4-08a |
| O11 | Fully furnished / kitchen | 3 · rent | `full_room_with_owned_item` | U · P4-11a | Open workshop · $2 · month | `grant_access` | U · P4-10a |
| O12 | Fully furnished / living room | 3 · rent | `full_room_with_owned_item` | U · P4-11a | Neighbourly favour · $1 · now | `draw_with_other` | U · P4-08 |
| O13 | Fully furnished / bathroom | 3 · rent | `full_room_with_owned_item` | U · P4-11a | Estate sale · $2 · now | `inspect_keep` | U · P4-08c |
| O14 | Fully furnished / laundry | 3 · rent | `full_room_with_owned_item` | U · P4-11a | Night market · $1 · now | `inspect_keep` | U · P4-08c |
| O15 | Fully furnished / garage | 3 · rent | `full_room_with_owned_item` | U · P4-11a | Rearrange · $1 · now | `swap_rooms` | U · P4-09c |
| O16 | Shared space / kitchen | 2 · rent | `own_alongside_other` | U · P4-11a | Cash in hand · $0 · now | `discard_for_cash` | U · P4-07a |
| O17 | Shared space / living room | 2 · rent | `own_alongside_other` | U · P4-11a | Showroom · $1 · now | `take_discard` | U · P4-09a |
| O18 | Shared space / bathroom | 2 · rent | `own_alongside_other` | U · P4-11a | Rent fundraiser · $2 · now | `income` | U · P4-07 |
| O19 | Shared space / laundry | 2 · rent | `own_alongside_other` | U · P4-11a | Room makeover · $1 · now | `replace_own` | U · P4-09b |
| O20 | Shared space / garage | 2 · rent | `own_alongside_other` | U · P4-11a | Group order · $2 · now | `draw_per_contributor` | U · P4-08 |
| O21 | House repairs / kitchen | 2 · rent | `own_item_in_room` | U · P4-11b | Odd jobs · $0 · now | `income_by_rooms` | U · P4-07 |
| O22 | House repairs / living room | 2 · rent | `own_item_in_room` | U · P4-11b | Guest pass · $1 · now | `use_draw_amenity` | U · P4-08d |
| O23 | House repairs / bathroom | 2 · rent | `own_item_in_room` | U · P4-11b | Change of plans · $0 · now | `exchange` | U · P4-08b |
| O24 | House repairs / laundry | 2 · rent | `own_item_in_room` | U · P4-11b | Free pickup · $1 · now | `discounted_install` | U · P4-09 |
| O25 | House repairs / garage | 2 · rent | `own_item_in_room` | U · P4-11b | Mutual aid · $0 · now | `give_and_reward` | U · P4-07a |
| O26 | Change of address | 2 · turn | `swap_bedrooms` | U · P4-11f | Payday · $0 · now | `income` | U · P4-07 |
| O27 | New flatmate | 2 · rent | `share_sleeping_room` | U · P4-11c | Swap meet · $1 · now | `group_exchange` | U · P4-08b |
| O28 | Spread out | 3 · rent | `own_in_distinct_rooms` | U · P4-11d | Delivery van · $2 · now | `draw_keep_offer` | U · P4-08a |
| O29 | Home office | 3 · rent | `own_bedroom_types` | U · P4-11d | Open workshop · $2 · month | `grant_access` | U · P4-10a |
| O30 | Matching set | 2 · rent | `own_items` | U · P4-11d | Neighbourly favour · $1 · now | `draw_with_other` | U · P4-08 |
| O31 | Flea market | 3 · turn | `sell_furnishings` | U · P4-11g | Estate sale · $2 · now | `inspect_keep` | U · P4-08c |
| O32 | Cash buffer | 2 · rent | `cash_at_least` | U · P4-11e | Night market · $1 · now | `inspect_keep` | U · P4-08c |
| O33 | Big spender | 2 · turn | `own_install_spending` | U · P4-11h | Rearrange · $1 · now | `swap_rooms` | U · P4-09c |
| O34 | Helping hand | 2 · turn | `pay_then_use_amenity` | U · P4-11i | Cash in hand · $0 · now | `discard_for_cash` | U · P4-07a |
| O35 | Common cause | 2 · turn | `resolve_shared_event` | U · P4-11j | Showroom · $1 · now | `take_discard` | U · P4-09a |
| O36 | Property portfolio | 4 · rent | `control_communal_rooms` | U · P4-11d | Rent fundraiser · $2 · now | `income` | U · P4-07 |
| O37 | Collector | 3 · rent | `own_items` | U · P4-11d | Room makeover · $1 · now | `replace_own` | U · P4-09b |
| O38 | Open house | 3 · rent | `own_in_distinct_rooms` | U · P4-11d | Group order · $2 · now | `draw_per_contributor` | U · P4-08 |
| O39 | Small footprint | 3 · rent | `own_items` | U · P4-11d | Odd jobs · $0 · now | `income_by_rooms` | U · P4-07 |
| O40 | Heavy lifting | 3 · rent | `own_items` | U · P4-11d | Guest pass · $1 · now | `use_draw_amenity` | U · P4-08d |
| O41 | Packed house | 2 · rent | `sleeping_room_full` | U · P4-11c | Change of plans · $0 · now | `exchange` | U · P4-08b |
| O42 | Room service | 2 · rent | `own_item_in_other_sleeping_room` | U · P4-11c | Free pickup · $1 · now | `discounted_install` | U · P4-09 |
| O43 | Downsizing | 2 · turn | `downsize_bedroom` | U · P4-11f | Mutual aid · $0 · now | `give_and_reward` | U · P4-07a |
| O44 | Split the bill | 2 · turn | `reduce_rent` | U · P4-11f | Moving day · $3 · now | `relocate` | U · P4-09c |
| O45 | Fresh start | 2 · turn | `relocate_owned` | U · P4-11h | Garage sale · $2 · now | `draw_and_give` | U · P4-08a |
| O46 | Second-hand deal | 2 · turn | `buy_installed` | U · P4-11g | House party · $4 · now | `draw_per_contributor` | U · P4-08 |
| O47 | Trade secrets | 2 · turn | `swap_opportunity_for_furnishing` | U · P4-11g | Overtime · $0 · month | `work_bonus` | U · P4-10 |
| O48 | Out of the box | 3 · turn | `install_acquired` | U · P4-11i | Flatpack weekend · $2 · now | `install_bundle` | U · P4-09 |
| O49 | Couch surfing | 3 · rent | `sleep_using_bed` | U · P4-11c | Spring clean · $0 · now | `reclaim` | U · P4-09b |
| O50 | Double shift | 3 · rent | `cash_and_amenities` | U · P4-11e | Clearance sale · $1 · month | `discount` | U · P4-10 |

## Primitive inventory

The workbook supplies natural-language text. This is the vocabulary in the newly authored JSON. The numbers below count sides, so a shared event counts twice.

**Furnishing** · `add_beds` × 2, `discount` × 4, `draw` × 1, `exchange` × 4, `income` × 1, `inspect_keep` × 4, `install_and_move` × 1, `install_bundle` × 2, `pay_draw` × 1, `peek_choose_deck` × 1, `reclaim` × 1, `relocate` × 1, `score_installed_decor` × 25, `take_discard` × 1, `work_bonus` × 1.

**Goal** · `buy_installed` × 1, `cash_and_amenities` × 1, `cash_at_least` × 1, `control_communal_rooms` × 1, `control_room` × 5, `downsize_bedroom` × 1, `full_room_with_owned_item` × 5, `install_acquired` × 1, `own_alongside_other` × 5, `own_bedroom_types` × 1, `own_in_distinct_rooms` × 2, `own_install_spending` × 1, `own_item_in_other_sleeping_room` × 1, `own_item_in_room` × 10, `own_items` × 4, `pay_then_use_amenity` × 1, `reduce_rent` × 1, `relocate_owned` × 1, `resolve_shared_event` × 1, `sell_furnishings` × 1, `share_sleeping_room` × 1, `sleep_using_bed` × 1, `sleeping_room_full` × 1, `swap_bedrooms` × 1, `swap_opportunity_for_furnishing` × 1.

**Event** · `discard_for_cash` × 2, `discount` × 2, `discounted_install` × 2, `draw_and_give` × 2, `draw_keep_offer` × 2, `draw_per_contributor` × 4, `draw_with_other` × 2, `exchange` × 2, `give_and_reward` × 2, `grant_access` × 2, `group_exchange` × 2, `income` × 4, `income_by_rooms` × 2, `inspect_keep` × 4, `install_bundle` × 2, `reclaim` × 2, `relocate` × 2, `replace_own` × 2, `swap_rooms` × 2, `take_discard` × 2, `use_draw_amenity` × 2, `work_bonus` × 2.
