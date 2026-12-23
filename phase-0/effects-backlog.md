# Phase 4 — Card effects

Draft GitHub issues for the [ruleset](../data/rulesets/mental_rental_ruleset.json). Each issue covers one observable behavior or a family sharing the same operation. The values below are fixture expectations. Read runtime values from the selected version. Test each listed ID and side through the rules engine, including cards sharing one event key. The [decision register](README.md#rules-audit-and-applied-decisions) identifies the experimental interpretations for `0.1.1-experiment.1`. Keep their tests version-specific, especially F16. Follow dependencies when sequencing work. P4-07 supplies the paid and free events for P4-06d.

## Resolution and payment

### P4-01 — Dispatch only typed card operations

- **Depends on** P1-02, P1-05, P1-13, P2-01. **Scope** Map furnishing effects, goal predicates and event keys to validated handlers. Document each operation’s timing, parameters, target, prerequisites and output. Resolve bounded ordered steps without recursion.
- **Rule and example** O08 and O26 share Payday and have distinct goals. An unknown operation must report the exact card, side and key.
- **Accept** Use the same preconditions for legal choices and execution. Reject unknown, malformed or unavailable operations explicitly. A failed step preserves state, turn, decks and random streams. Record actual resolutions.
- **Verify** `pytest -q -k effect_registry` with a valid fixture, bad target, malformed magnitude, missing handler and failed second step. **Exclude** Executing strings and registering placeholder successes.

### P4-01a — Enforce one amenity per primary action

- **Depends on** P4-01, P1-06, P3-06. **Scope** Resolve eligible Work, Draw and Play amenities by installed instance and permission.
- **Rule and example** A borrowed Coffee maker may improve one Work. Granting access alone never adds a bonus. Under D10 the grant follows an in-play item until turn end and ends when it leaves play.
- **Accept** Reject unowned, unpermitted, mistimed or second amenity uses. Bonus draws and installs cannot start another amenity or event. Record the chosen source and user.
- **Verify** `pytest -q -k amenity_allowance` with transfer, relocation, removal, expired access and nested-bonus attempts. **Exclude** Passive rent and sleeping capacity.

### P4-01b — Resolve one held event as an atomic Play

- **Depends on** P4-01, P1-06, P1-08, P3-02. **Scope** Reserve the instance, validate required choices, targets, consent, stock and payment before committing. Route immediate and temporary cards to their proper zones.
- **Rule and example** A resolving event cannot draw itself. An optional quantity still requires one operation. Immediate resolution finishes before another trade.
- **Accept** One successful Play consumes one action and resolves once. Failure costs nothing. A banked goal cannot become an event. Under D15 an eligible recycled event begins a fresh choice.
- **Verify** `pytest -q -k event_lifecycle` with self-draw, missing consent, zero quantity, double submission and recycling fixtures. **Exclude** Event-specific outcomes.

### P4-01c — Fund shared events and calculate one final price

- **Depends on** P4-01a, P4-01b, P3-03. **Scope** Validate contributors and the exact bank payment, then apply the largest eligible discount per cost. Expose actual contributions and final price to triggers.
- **Rule and example** For a $4 shared event with three declared contributors and a $2 discount, collect $3. Each pays at least $1, including the actor. A solo cost may reach zero under D09. Printed prices ignore discounts.
- **Accept** Reject missing contributors, unaffordable shares, overpayments and funding a free event. Require no contributors for a free event. Charge all parties together only after consent.
- **Verify** `pytest -q -k event_funding` with competing discounts, zero, solo, shared floor and invalid splits. **Exclude** Assigning a funding strategy.

## Furnishings

### P4-02 — Attribute installed décor points to the final owner

- **Depends on** P4-01, P1-09, P1-12, P3-04. **Scope** Score F01, F02, F03, F04, F05, F11, F12, F13, F14, F15, F21, F22, F23, F24, F25, F31, F32, F33, F34, F35, F41, F42, F43, F44 and F45.
- **Rule and example** An installed F05 contributes 4 VP to its current owner even if another person controls the bedroom.
- **Accept** Derive each item’s printed points once at surviving lease end. Reclaim removes the contribution and transfer redirects it. Held décor contributes zero.
- **Verify** `pytest -q -k installed_decor` parameterised by ID, legal room, transfer and reclaim. **Exclude** Banking those points as goals.

### P4-03 — Pay PC income before rent

- **Depends on** P4-01, P1-11, P3-04. **Scope** Resolve F06 at the passive-income step.
- **Rule and example** A PC owner with $7 can meet an $8 share. A resident with borrowed access receives no payment.
- **Accept** Pay only the current owner of each installed instance, once before collection. Show the income source in the ledger.
- **Verify** `pytest -q -k pc_income` with a pre-settlement sale, removal and a shortfall avoided by $1. **Exclude** Work bonuses.

### P4-03a — Derive sleeping capacity from beds

- **Depends on** P4-01, P1-09, P1-10, P3-04, P3-05. **Scope** Add one bed for F08 in R02 or R03 and F26 in R06.
- **Rule and example** Installing F26 allows one living-room sleeper. Selling it in place preserves the sleeper.
- **Accept** Reject F08 in R04. A move or removal leaving any sleeper without accommodation fails unless the same transaction lawfully rehouses them. Preserve resident consent and agreed rent.
- **Verify** `pytest -q -k bed_capacity` with both beds, occupied sale, failed removal and agreed rehousing. **Exclude** Automatically moving residents.

### P4-04 — Add the Coffee maker Work bonus

- **Depends on** P4-01a, P1-07. **Scope** Apply F17 once on a permitted Work.
- **Rule and example** The trial $7 wage becomes $8 with F17. Event bonuses are independent.
- **Accept** Separate wage and bonus in the ledger. Plain Work stays available with all tokens committed.
- **Verify** `pytest -q -k coffee_work` with owner, guest, missing access and edited wage. **Exclude** Temporary event registration.

### P4-04a — Exchange one card after Work

- **Depends on** P4-01a, P1-07, P1-08. **Scope** Support F09 from hand into the same deck type and F46 from a held Furnishing into the visible top Furnishing discard.
- **Rule and example** F46 must secure the old discard before depositing the outgoing card. D15 sends exchanged cards to their matching discard.
- **Accept** Allow declining the exchange. If no replacement is available, ordinary Work remains legal. Preserve the identities and order of other cards.
- **Verify** `pytest -q -k work_exchange` with both deck types, empty stock and the just-discarded-card trap. **Exclude** Extra Work income.

### P4-04b — Offer a paid Opportunity after Work

- **Depends on** P4-01a, P1-07, P1-08. **Scope** Resolve F50 after wages.
- **Rule and example** Working from $0 at $7 and taking F50 leaves $5 and one additional Opportunity.
- **Accept** Require an available card and sufficient post-wage cash. Declining leaves the full wage. No secondary amenity applies.
- **Verify** `pytest -q -k barber_draw` with refusal, stock exhaustion and a low-wage variant. **Exclude** General card purchases.

### P4-05 — Inspect a private draw and choose one card

- **Depends on** P4-01a, P1-08. **Scope** F07 inspects two Opportunities, F18 two Furnishings, F48 three Furnishings and F49 three Opportunities.
- **Rule and example** F48 requires a one-slot choice if present. F49 prefers a 2 VP goal. Each constrained draw defaults to the first inspected card if no match exists.
- **Accept** Handle short stock, restrict choices to eligible IDs and record the private bottom order. Other seats cannot see inspected identities. An empty unrecyclable deck is unavailable.
- **Verify** `pytest -q -k inspect_draw` with multiple matches, no match, one remaining card and replay. **Exclude** Exposing future draw order.

### P4-05a — Choose a deck after a private peek

- **Depends on** P4-01a, P1-08. **Scope** F19 reveals one available top card privately before the actor selects the draw deck.
- **Rule and example** Inspect a Furnishing, then choose an Opportunity. Apply the versioned inspection rule to any unchosen card.
- **Accept** Record the peek and choice in order. Draw once from the chosen legal deck. Retain every card instance and protect the peek from other seats.
- **Verify** `pytest -q -k recipe_file` with same-deck, switched-deck and unavailable-deck paths. **Exclude** Peeking twice or using another Draw amenity.

### P4-05b — Exchange only the card just drawn

- **Depends on** P4-01a, P1-08. **Scope** F28 may swap a drawn Furnishing for the top Opportunity. F29 reverses the direction.
- **Rule and example** An old card of the same type cannot stand in for the newly drawn instance. Reserve the replacement before the matching discard.
- **Accept** Permit retaining the draw, reject a wrong source, and preserve the ordinary draw when exchange is unavailable.
- **Verify** `pytest -q -k drawn_card_exchange` in both directions with empty replacement and duplicate definitions. **Exclude** Trading with another seat.

### P4-05c — Pick up a visible discard instead of drawing

- **Depends on** P4-01a, P1-08. **Scope** F39 replaces the entire Draw with the top discarded Furnishing.
- **Rule and example** With two visible pile entries only the top instance is eligible.
- **Accept** Move it once to hand, leave both deck orders intact and suppress this choice when the discard is empty.
- **Verify** `pytest -q -k repair_bench` with empty, single and multiple discards. **Exclude** Installing the recovered item.

### P4-06 — Price qualifying installations and events

- **Depends on** P4-01c, P1-09. **Scope** F10 discounts bedroom installations, F47 one-slot installations, F20 shared events with at least two contributors and F27 events.
- **Rule and example** F20 reduces a $4 two-person event to $2. F10 and F47 cannot both discount the same Play.
- **Accept** Filter by target and access, use one amenity, respect payment floors and ignore discounts for printed-cost instructions.
- **Verify** `pytest -q -k play_discounts` for each ID, a wrong target, discount overlap and a zero floor. **Exclude** Altering printed prices.

### P4-06a — Place two furnishings in one Play

- **Depends on** P4-01a, P1-09a, P4-03a. **Scope** F16 enables two Kitchen installations. F36 enables two compatible furnishings. Check payment, two claims, resident consent and final fit together.
- **Rule and example** Under revised D06 the one-slot F16 leaves two free slots in R05 for F11 and F12. The original two-slot version cannot accommodate that pair alongside F16.
- **Accept** Place both items with one Play or neither. Keep the enabling amenity installed and allow one authorised replacement per initially full room. One available token, missing consent, excess cost or an incompatible second card invalidates the bundle. Record both installation facts.
- **Verify** `pytest -q -k double_install` with both F16 versions, F36 and a failed second placement. **Exclude** Changing R05 capacity.

### P4-06b — Move installed items with owner consent

- **Depends on** P4-01a, P1-09, P4-03a. **Scope** F37 uses the entire Play to relocate one or two installed items. F40 combines one paid installation with relocating one other installed item.
- **Rule and example** A moved F41 can switch between R07 and R08 with its existing claim and no new installation price.
- **Accept** Check all affected approvals, destinations, beds and final fit. Preserve moved claims, charge only the new install, and update control once for the committed result.
- **Verify** `pytest -q -k relocation_amenities` with missing consent, invalid final fit and duplicate targeting. **Exclude** A second primary action.

### P4-06c — Recover an item immediately before installation

- **Depends on** P4-01a, P1-10, P4-03a. **Scope** F38 optionally returns an owned item in a different room to hand before an installation.
- **Rule and example** Returning a bedroom item can supply the claim for a kitchen installation at the token limit.
- **Accept** Enforce ownership, room difference, sleeper safety and the versioned reclaim policy. Failed installation restores the original item and claim.
- **Verify** `pytest -q -k storage_rack` with optional skip, same-room rejection and token reuse. **Exclude** Returning another player’s property.

### P4-06d — Draw once after a paid event

- **Depends on** P4-01c, P1-08, P4-07. **Scope** Use F30 on an eligible event Play, checking stock for the bonus.
- **Rule and example** Under D09 positive actual payment triggers F30. A free Payday grants no bonus.
- **Accept** Resolve the event first, then draw one Furnishing without chaining. Apply the configured stock rule before any irreversible payment.
- **Verify** `pytest -q -k sound_system` with paid Rent fundraiser, free Payday, zero actual cost and empty stock. **Exclude** Combining F30 with a second amenity.

## Opportunity events

### P4-07 — Pay bank income to the correct recipients

- **Depends on** P4-01c, P1-09. **Scope** Payday O08/O26, Rent fundraiser O18/O36 and Odd jobs O21/O39.
- **Rule and example** Payday gives the actor $4. Rent fundraiser gives two distinct others $2 each. Odd jobs pays $1 per distinct communal room containing an owned item, capped at $4.
- **Accept** Reject duplicate or self-selected fundraiser targets. Two items in one room generate $1. D15 rejects zero qualifying rooms. Record costs and receipts separately.
- **Verify** `pytest -q -k bank_events` covering both cards per event, zero, duplicates and the cap. **Exclude** Player-funded income transfers.

### P4-07a — Reward discarding or giving another hand card

- **Depends on** P4-01c, P3-03. **Scope** Cash in hand O16/O34 and Mutual aid O25/O43.
- **Rule and example** Discard another held card for $5 or give another held card to a consenting housemate for $1 each from the bank.
- **Accept** Reject the resolving instance, missing card or absent consent. The movement and payout commit together.
- **Verify** `pytest -q -k hand_income` with both card types, refused gift and attempted self-discard. **Exclude** Creating a separate negotiated sale.

### P4-08 — Distribute promised cards in order

- **Depends on** P4-01c, P1-08. **Scope** House party O03/O46 deals Opportunities to contributors. Group order O20/O38 deals Furnishings to contributors. Neighbourly favour O12/O30 deals Furnishings to the actor and one consenting other.
- **Rule and example** The first two events require at least two contributors and deal clockwise from the actor. Neighbourly favour gives the actor the first card.
- **Accept** Reserve every promised card before payment. Reject insufficient stock or missing participants. Only recipients see their own draws.
- **Verify** `pytest -q -k promised_draws` with skipped seats, exact stock and one card short. **Exclude** Bonus amenity chains.

### P4-08a — Keep and distribute drawn Furnishings

- **Depends on** P4-01c, P1-08, P3-03. **Scope** Garage sale O02/O45 and Delivery van O10/O28.
- **Rule and example** Garage sale draws three and gives at least one to a consenting other. Delivery van draws two, keeps one and offers the other. Refusal discards the offered card.
- **Accept** Enforce D04 stock requirements and each recipient rule. Preserve the kept, transferred or discarded instance IDs. A missing required recipient invalidates Garage sale.
- **Verify** `pytest -q -k distribute_furnishings` with acceptance, refusal, a zero gift and short stock. **Exclude** Charging the recipients.

### P4-08b — Exchange held cards for reserved draws

- **Depends on** P4-01c, P1-08. **Scope** Swap meet O09/O27 and Change of plans O23/O41.
- **Rule and example** Swap meet permits one exchange per consenting participant, clockwise from the actor, from either deck. Change of plans exchanges one or two other cards for the same count from a single chosen deck.
- **Accept** Require an operation and secure replacements before discarding. Never recycle the resolving card into the draw. Respect private hands and participant choices.
- **Verify** `pytest -q -k exchange_events` with opt-out, two replacements, mixed-deck request and exhausted stock. **Exclude** Exchanging banked goals.

### P4-08c — Select cards from private event inspections

- **Depends on** P4-01c, P4-05. **Scope** Estate sale O13/O31 and Night market O14/O32.
- **Rule and example** Inspect up to four available Furnishings and keep one or two, or inspect up to three Opportunities and keep one.
- **Accept** Require an eligible keep, bottom the remainder in the recorded order and preserve private inspection contents. An empty inspection cannot consume an action.
- **Verify** `pytest -q -k inspect_events` with partial stock, multiple legal choices, rejected zero and replay. **Exclude** Additional amenity use.

### P4-08d — Borrow a Draw ability through Guest pass

- **Depends on** P4-01c, P4-05 through P4-05c. **Scope** Guest pass O22/O40 uses one consenting owner’s installed Draw amenity for a bonus Draw.
- **Rule and example** Use another player’s Pantry to inspect Furnishings. Guest pass consumes the sole amenity allowance.
- **Accept** Reject a Work target, missing permission and second amenity. Apply the selected Draw operation once with normal privacy and availability checks.
- **Verify** `pytest -q -k guest_pass` with permitted inspection, visible discard, refusal and empty stock. **Exclude** An ongoing access grant.

### P4-09 — Install from hand at printed or discounted cost

- **Depends on** P4-01c, P4-06a. **Scope** Flatpack weekend O05/O48 installs one or two held items at printed prices. Free pickup O24/O42 installs one with a $3 discount.
- **Rule and example** Flatpack ignores a sale discount on installation. Free pickup can lower an item’s cost to zero without waiving the event’s own cost.
- **Accept** Validate all payment, slot, consent and token requirements together. Record each installed item for goal checks. No extra amenity fires from a bonus installation.
- **Verify** `pytest -q -k installation_events` with one and two installs, price floors, competing discounts and invalid final fit. **Exclude** Making these installations free actions.

### P4-09a — Recover and optionally install the top discard

- **Depends on** P4-01c, P4-05c, P1-09. **Scope** Showroom O17/O35 puts the top discarded Furnishing into hand and permits installation at printed cost.
- **Rule and example** The actor may keep the item even if all tokens are committed.
- **Accept** Require a visible discard. Resolve the selected keep or install path once. Validate the event price and any requested installation together.
- **Verify** `pytest -q -k showroom` with an empty discard, a keep, discounted surroundings and insufficient funds. **Exclude** Searching deeper in the pile.

### P4-09b — Return owned items and restore claims

- **Depends on** P4-01c, P4-03a, P1-10. **Scope** Spring clean O06/O49 returns one or two owned installed items. Room makeover O19/O37 returns one and installs a different held item in the same room with a $2 discount.
- **Rule and example** A makeover can reuse the returned claim, subject to legal placement. It cannot reinstall the same instance.
- **Accept** Protect sleepers and ownership. Check net claims and room fit. A failed replacement restores the prior installation.
- **Verify** `pytest -q -k return_events` with a two-item return, wrong room, occupied bed and duplicate item. **Exclude** Selling items to the bank.

### P4-09c — Relocate or swap installed items by event

- **Depends on** P4-01c, P4-06b. **Scope** Moving day O01/O44 relocates one to three installed items. Rearrange O15/O33 swaps the rooms of two compatible installed items.
- **Rule and example** Two owners can exchange compatible items between R07 and R08 with both approvals, even if each room starts full and only the final arrangement fits.
- **Accept** Preserve claims and ownership, validate final occupancy and consent, recompute control, and charge no new installation price.
- **Verify** `pytest -q -k relocation_events` with incompatible targets, partial consent, full-room swap and excessive count. **Exclude** Ownership transfers.

### P4-10 — Apply and expire month-long economic effects

- **Depends on** P4-01c, P4-04, P4-06, P1-11. **Scope** Overtime O04/O47 adds $2 to Work for everyone. Clearance sale O07/O50 discounts installations by $2 for everyone.
- **Rule and example** After Overtime, one Coffee maker Work earns $10 at the trial wage. A second active Overtime is illegal. Clearance can coexist.
- **Accept** Activate face up after resolution, apply to later eligible actions only and discard at settlement expiry. Respect the largest discount, printed-cost exception and immediate terminal checks.
- **Verify** `pytest -q -k monthly_events` with duplicate names, both effects together, a final-turn activation and the next month. **Exclude** Retroactive payments.

### P4-10a — Grant and expire access to one named amenity

- **Depends on** P4-10, P4-05, P3-06. **Scope** Open workshop O11/O29 grants everyone free access to one installed Work or Draw amenity.
- **Rule and example** Select F17. Another player can use it this month without paying its owner, still subject to the action allowance.
- **Accept** Reject a Play target. Follow the named instance through permitted ownership or location changes under D10. End the effect on removal or expiry. Reinstallation cannot revive the expired grant.
- **Verify** `pytest -q -k open_workshop` with sale, move, early removal and settlement. **Exclude** Permanent changes to ownership.

## Opportunity goals

### P4-11 — Open a scoring window and bank one eligible goal

- **Depends on** P4-01b, P1-11, P1-12, P2-01. **Scope** Offer free scoring immediately after an eligible transaction or fully paid settlement. Use D08’s optional banking and D15’s recycled-card treatment.
- **Rule and example** When two held goals qualify for one transaction, the player may choose one or decline. Newly received cards cannot score the transaction that supplied them.
- **Accept** Require prior possession for action and trade goals and enforce own-turn timing. Allow one goal per player per transaction, and one per player per paid settlement. Publish a banked card, credit printed VP once and prevent reuse. Skip settlement scoring on shortfall or eviction.
- **Verify** `pytest -q -k goal_window` with simultaneous choices, refusal, illegal late banking, two players, shortfall and replay. **Exclude** Automatic policy selection.

### P4-11a — Check control, fullness and shared ownership by room

- **Depends on** P4-11, P1-09. **Scope** Evaluate control O01, O02, O03, O04, O05, fullness with an owned item O11, O12, O13, O14, O15, and shared ownership O16, O17, O18, O19, O20 for the configured rooms.
- **Rule and example** Two owners with one slot each in R07 satisfy shared ownership and fullness, while neither controls the room.
- **Accept** Use the named room and current installed slots at paid settlement. Empty or tied rooms have no controller. Fullness requires the claimant’s own item.
- **Verify** `pytest -q -k room_goal` per goal with tied, empty, other-room and sole-owner cases. **Exclude** Counting residents as item owners.

### P4-11b — Check installed categories in the named room

- **Depends on** P4-11, P1-09. **Scope** Décor O06, O07, O08, O09, O10 and amenities O21, O22, O23, O24, O25.
- **Rule and example** F11 in the kitchen qualifies its owner for O06 and does not qualify them for O21.
- **Accept** Match owner, installed zone, room ID and type at paid settlement. A sale transfers eligibility and a reclaim removes it.
- **Verify** `pytest -q -k category_goal` with all ten IDs and wrong owner, room and type. **Exclude** Requiring room control.

### P4-11c — Check current sleeping arrangements

- **Depends on** P4-11, P4-03a, P3-05. **Scope** O27 shared sleeping room, O41 full sleeping room, O42 property in another sleeper’s room where the claimant does not live and O49 living-room Sofa bed.
- **Rule and example** An F26 owner who sleeps elsewhere cannot claim O49. Its actual sleeper may qualify.
- **Accept** Evaluate the latest legal arrangement at paid settlement. Count furnishing slots for O41. Exclude vacant rooms and the claimant’s shared residence from O42.
- **Verify** `pytest -q -k sleeping_goal` with a move, shared bedroom, vacant room and changed bed owner. **Exclude** Using the starting bedroom as a proxy.

### P4-11d — Check installed portfolios and control thresholds

- **Depends on** P4-11, P1-09. **Scope** O28 three rooms, O29 bedroom amenity and décor, O30 two décor in one room, O36 two communal rooms controlled, O37 three décor, O38 two bedrooms, O39 three one-slot items and O40 two two-slot items.
- **Rule and example** Under D16 counts are minima and O29 requires both types in the same bedroom. Three two-slot items qualify for O40.
- **Accept** Distinguish items, slots and distinct rooms. Count only current claims for ownership predicates and unique control for O36. Evaluate at paid settlement.
- **Verify** `pytest -q -k portfolio_goal` below, at and above each threshold, including split bedrooms and a control tie. **Exclude** Hand cards.

### P4-11e — Check cash after rent

- **Depends on** P4-11, P4-03. **Scope** O32 needs at least $10 after rent. O50 needs at least $6 plus two or more installed amenities.
- **Rule and example** With $13 before rent and a $4 share, a PC owner ends on $10 and can qualify for O32.
- **Accept** Use the post-payment balance and current ownership. Block both goals after any household shortfall.
- **Verify** `pytest -q -k cash_goal` with boundary values, one versus two versus three amenities, and an unpaid neighbour. **Exclude** Using pre-rent cash.

### P4-11f — Score an agreed change to bedrooms or rent

- **Depends on** P4-11, P3-05. **Scope** O26 a single bedroom swap, O43 a move to fewer printed bedroom slots and O44 a reduction in agreed rent of at least $2.
- **Rule and example** A swap from R01 to R04 can meet both O26 and O43, allowing only one to bank from that transaction. Rent is evaluated independently.
- **Accept** Compare the actor’s agreed before and after values for one committed own-turn deal. Reject proposed, void or unrelated changes.
- **Verify** `pytest -q -k housing_trade_goal` with equal-size bedrooms, a $1 reduction, a $2 reduction and a refusal. **Exclude** Combining separate deals.

### P4-11g — Score sales, purchases and card exchanges

- **Depends on** P4-11, P3-03, P3-04. **Scope** O31 one cash sale of two or more furnishings to the same housemate, O46 a cash purchase of an installed furnishing and O47 an exchange of another Opportunity for a Furnishing.
- **Rule and example** O46 requires a positive cash payment to a different owner. O31 may combine held and installed items in the same sale under D08. O47 cannot spend its own scoring instance.
- **Accept** Check one committed own-turn transaction and exact asset directions. Two buyers, separate trades or a gift fail the corresponding sale test.
- **Verify** `pytest -q -k asset_trade_goal` with multiple zones, split buyers, a held purchase and the wrong Opportunity. **Exclude** Bank sales.

### P4-11h — Score installation spending and relocation

- **Depends on** P4-11, P4-09, P4-09c. **Scope** O33 tests actual personal installation spending of at least $4 on one item. O45 tests relocation of a claimant-owned item to a different room.
- **Rule and example** Paying $2 each for two items cannot meet O33. Moving one’s own F41 between compatible rooms can meet O45.
- **Accept** Use committed own-turn facts, including bonus installations. Ignore event fees, other players’ payments and moves of rival property.
- **Verify** `pytest -q -k placement_goal` with discounts, an exact $4 payment, another owner’s item and failed moves. **Exclude** Treating relocation as installation.

### P4-11i — Link earlier turn facts to use or installation

- **Depends on** P4-11, P3-03, P3-06, P4-04, P4-09. **Scope** O34 requires paid access to another owner’s amenity followed by its use. O48 requires installation of a furnishing acquired from another player this turn.
- **Rule and example** Paying for one amenity and using a different instance fails O34. Buying an item on a prior turn fails O48.
- **Accept** Link facts by actor, turn and instance. Under D08, require the goal before the completing transaction and allow earlier evidence from that turn. Include bonus installs. Replay before the second step preserves eligibility. Clear turn history at the boundary.
- **Verify** `pytest -q -k linked_turn_goal` with paid and free access, identical definitions, stale facts and replay. **Exclude** Future promises.

### P4-11j — Score joint event funding

- **Depends on** P4-11, P4-01c, P4-08. **Scope** O35 recognises an event resolved on the claimant’s turn with their own and another player’s positive contribution.
- **Rule and example** Two players funding Group order can qualify the active player. Receiving a card without contributing cannot.
- **Accept** Check actual settled contributions and successful resolution. Reject pledges, overpayment, solo funding and failed events.
- **Verify** `pytest -q -k shared_funding_goal` with a valid split, a declined contribution and insufficient draw stock. **Exclude** Scoring from voluntary gifts.

## Release gate

### P4-12 — Verify every enabled card side before a baseline run

- **Depends on** P4-01 through P4-11j including suffix tickets, P1-13 and P2-02. **Scope** Join each loaded furnishing, goal and event side to its handler, decision version and direct test evidence. Report implemented, unsupported, experimental and unresolved entries separately.
- **Rule and example** The current inventory requires 50 furnishing, 50 goal and 50 event checks. Two cards sharing Payday require separate event-side tests. Derive expected counts from the selected edition.
- **Accept** Refuse a full run for an unverified or missing included side even if it would remain undrawn. Name the affected IDs, sides and reasons. Explicit reduced scenarios record exclusions and their own hash. Verify replay and all invariants after successful and rejected multi-effect cases.
- **Verify** `pytest -q -k effect_coverage` with an omitted side, an unsupported operation, duplicate instances, an experimental variant and a reduced scenario. Run `pytest -q` for the complete gate. **Exclude** Silent card removal, fabricated success and balance claims.
