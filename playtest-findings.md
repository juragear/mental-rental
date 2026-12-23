# Mental Rental · Secret commitments

## What to test next

Keep the public promise and simultaneous reveal. Let players secretly offer any affordable top-up and return excess in rotating order. Compare the play experience with the one-dollar version. Leave the obligatory equal split and signed exchanges intact. Then test one targeted benefit for controlling a room. Avoid introducing new points or penalties until players have tried the bargain at the table.

## Does betrayal pay?

Across 1,024 leases there were 11,033 months, 3,283 secret votes and 7,511 positive promises. Players broke 899 promises (12.0%) in 357 games. A player who openly refused, or who committed money that was returned, did not betray anyone.

For each breach I replayed the lease with only that promise restored. The same public gap, spare balances, promises and other votes were checked before comparing outcomes. Later decisions can diverge. These comparisons share games and are not independent trials.

| Result for the promise breaker | Count |
| --- | ---: |
| Saved one dollar immediately | 465 |
| Would have kept the dollar anyway | 434 |
| Won only when breaking the promise | 41 |
| Won only when keeping it | 31 |
| Same personal win or loss | 827 |

Only 18 breaches turned a covered bill into an immediate strike. In 860 cases rent was covered anyway. In 21 the full promises were already insufficient. In seed 2, month 3, P3 pledges a dollar toward a two-dollar gap. P4 and P1 cover it. Restoring P3's contribution frees P1's dollar and changes the eventual winner from P3 to P4. Compare [the reveal](outputs/Secret-2-minimum-P3.html#184) and [the restored promise](outputs/Promise-kept.html#184).

The same bot profiles needed explicit rules for this new decision. Cooperative, solo and hoarder profiles honour pledges. The freeloader openly refuses. The minimum payer trusts others' announced amounts, including in resistance trials. The token leech risks breaking a promise unless eviction is imminent. The builder does so to preserve an affordable furnishing purchase. The random bot tosses a seeded coin. Everyone except the open refuser pledges when able, up to the gap and cap. Bots do not remember betrayal or retaliate. The 12% rate describes these scripts in this mix. It is not a prediction of human behaviour.

## What is costing the household the lease?

| Same 32 seeds and 32 configurations per seed | Surviving leases out of 1,024 |
| --- | ---: |
| Previous default split and voluntary coverage | 877 |
| Secret choice of zero or one dollar | 731 |
| Same cap, every pledge honoured | 721 |
| Secret amounts up to available surplus and gap | 872 |
| One-dollar cap, rotating helper selection | 731 |

In 705 secret rounds the house had enough spare cash to cover rent but too few people could contribute under the one-dollar cap. Even perfect trust could not solve those rounds. The flexible version also scales the amounts promised. These are matched simulations with paths that diverge over time. The cooperative baseline alone survived 31 of 32 games under the cap. The broader stress mix intentionally includes destructive play.

## Which decisions are missing?

### Room control

A unique leader by occupied slots controls the room. Ties are neutral. Control changed between players in 709 games, counting a takeover after a tie. Only 9 of 7,059 turns with a legal challenge used it, all by random bots. Controller-authorised replacement appeared among legal options on 11,477 turns and was never selected. The regular policies avoid displacement. A separate bot taking legal challenges whenever it could won 47 of 128 games, using 75 challenges. The same seats under cooperative play won 31 of 128. This is a useful reason to improve bots before changing the rule. It does not establish that every challenge was good.

Bathroom and laundry control changed only once and three times respectively across the entire main batch. Both have two slots. Splitting them one each creates a tie. The garage changed hands 376 times. Test a room-specific privilege a controller can sell. For example a kitchen controller could offer someone a discount on an installation in return for rent relief. First test access bargaining with the existing coffee maker permission. Resolve who benefits if the owner and controller differ before adding another right.

### Opportunity effects

Every enabled event was played somewhere. Across 1,024 games bots played 7,548 events, about 7.4 per game, 0.68 per month or 1.84 per player per game. Shared funding covered 3,189 (42.2%). Players banked 1,796 cards as goals. The 32 cooperative games averaged 8.13 plays. The eight enabled Opportunity cards have five distinct event names. The opening hands exhaust this deck.

| Event | Plays | Shared | Banked goal sides | What to test |
| --- | ---: | ---: | ---: | --- |
| Odd jobs | 2,709 | 0 | 326 | Average income was $1.31. Work pays $7 before bonuses. The bot blindly favours actor-income events. Try granting a bonus after using two communal rooms. |
| Rent fundraiser | 2,369 | 2,198 | 336 | Two actions grant $4 to others. The initiator needs a reason to spend an action. Test making the recipients offer a card or rent relief first. |
| Payday | 1,371 | 0 | 260 | $4 for one action loses to Work on cash alone. Test making this a negotiated source of emergency cash at inspection. |
| Overtime | 1,025 | 991 | 169 | In 199 plays no later Work collected a bonus. Teach bots to count remaining work opportunities before funding it. |
| Clearance sale | 74 | 0 | 705 | All plays came from random bots. In 27 plays nobody used the discount. Test letting the initiator immediately install one item at the discount. |

Legal event instances can overlap in one turn. Clearance sale had 31,729 card-turn opportunities and its two goal sides were frequently banked. Low event usage does not mean the whole card is useless.

### Furniture, movement and trading

All 29 enabled furnishings were installed. Double beds and sofa beds were installed 626 times combined, but the bots never negotiate moving in together. Reclaim was available on 73,421 turns and was never selected. The primary-action chooser omits it. Bedroom moves, shared rent tied to room use, installed-item transfers and access trades need bot support before drawing conclusions about demand. Start with an offer like “I'll let you share my bedroom if you take $2 of my rent.” Test whether the vacated space has an immediate use.

Of 39,783 opening sale offers, 10,928 repeated the same seller, buyer, item and price within a lease. The surrounding situation may have changed. Test waiting for a change in price, affordability or space before repeating a rejection. The current bots do not react to prior betrayals. A useful first memory would be demanding an immediate trade from someone who broke a promise last month.

### Simulation bias

Rotating only player names across four copies of each cooperative opening changed the winning seat in 29 of 32 deals. P1 helped 239 times, P4 only 32. The old code checks helpers in name order. The optional rotating policy changes which helper is considered first. Under rotation all 32 deals kept the same winning position across names and each name contributed 126 times. In the full sensitivity run the breach rate was 852 of 7,408 (11.5%). Do not use the original player IDs as a measure of player skill.

## Reproduction

The full game has more cards. These experiments use 29 furnishings and 8 opportunities. No rule changes beyond the secret phase were applied to the main trial. Run from the project root using fresh output folders. The main batch is in [outputs/secret-v1](outputs/secret-v1) and the [notebook](notebooks/Secret_Commitments.ipynb) reads the original exports. The detailed repeat audit is under details.

```sh
export PYTHONPATH=src
python -m mental_rental.experiments outputs/new --mode secret --seeds 32
python -m mental_rental.forks outputs/new
python -m mental_rental.audit outputs/new
python -m mental_rental.audit outputs/new --probe
python -m mental_rental.seat_check outputs/new
python -m mental_rental.seat_check outputs/new --rotating
```

For sensitivity runs replace secret with honour, flex or rotating and choose a fresh output directory. The paired trial compares the same openings and records seeds, agent settings, configuration and hashes. The challenge probe is additional to the main games.
