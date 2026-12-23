# Who has the bathroom key?

Try [the offline replay](outputs/Territory.html#338). In month six P3 pledges $1 then votes $0. P1 covers the gap. P3 would have paid $0 even with an honest vote. At event 369 P4 refuses P3 the bathroom bonus. At 414 P3 pays to replace P4’s mosaic with a vanity and takes the bathroom. This is an emergent sequence. The challenge policy values knocking out a four-point item and taking control. It has no explicit revenge motive for a denied key.

## Trial rules

Use the neighbours variant of [territory-v1](data/scenarios/territory.json). Whoever occupies the most slots holds the key. Ties suspend the perk. One use per tile each month, one key per action, judged before the action. Taking over a spent room does not refresh it. The controller can keep the key, sell its use or refuse. No one can block the basic action.

A key adds $1 after a qualifying action. Add another $1 if the user’s bedroom shares an edge with that tile. The owner uses it free. Visitors pay $1 from the proceeds, so only neighbours can make a profitable deal. Installation costs must be affordable first. A seller can refuse if saving a shift for rent. Fees are fixed for this trial.

| Room | Qualifying action | Uses | Sold |
|---|---|---:|---:|
| Master bedroom | Install an item with printed cost $3 or more | 160 | 58 |
| Front bedroom | Work in round one | 438 | 39 |
| Back bedroom | Work in round two | 149 | 37 |
| Small bedroom | Act with less than $6 on hand | 919 | 149 |
| Kitchen | Work either round | 765 | 103 |
| Living room | Play an opportunity event | 281 | 112 |
| Bathroom | Act with one token left | 941 | 393 |
| Laundry | Draw a card | 855 | 352 |
| Garage | Install a furnishing | 590 | 256 |

Counts combine access to compatible cards, placement, control and demand. The bathroom and laundry also share a furnishing pool. Test swapping front and back triggers on the same layouts before changing payouts. The next design experiment could let the living room controller sponsor an event token in exchange for a share of the payout.

## Results

Each row uses seeds 0–11. Each seed has one cooperative table plus a minimum payer, leech or builder rotated through all four seats against three cooperative opponents. The 156 games per row reuse 12 layouts. These are scripted policies, with no human playtest or learned model. All use rotating helpers, $24 rent and the $1 secret top-up cap. The first room row also introduces placement preferences and late-game temptation. The remaining rows isolate changes relative to the stated parent.

| Variant | Survived | Key sales | Communal controller changes | Broken pledges | Avoidable short months |
|---|---:|---:|---:|---:|---:|
| Base | 136 | 0 | 165 | 190 | 6 |
| Rooms at $2 | 156 | 3,998 | 141 | 121 | 2 |
| Add edge bonus | 155 | 4,039 | 161 | 120 | 5 |
| Add décor points | 156 | 3,951 | 165 | 129 | 7 |
| Add two-month memory | 155 | 3,896 | 172 | 180 | 22 |
| Memory with $6 wage | 155 | 3,770 | 160 | 163 | 20 |
| Memory with challenges and $7 wage | 156 | 3,952 | 346 | 178 | 25 |
| Challenges with $1 keys and no memory | 149 | 1,564 | 297 | 155 | 9 |
| Neighbours with $1 keys and memory | 145 | 1,499 | 300 | 195 | 24 |

Controller changes count a different named leader after an earlier leader, even across a tie. The challenge policy spends only above the rent reserve to punish a recent bluff, remove a valuable rival piece or gain a majority. Without this policy these bots never challenge. In neighbours they challenged 161 times across 99 games.

Broken pledges count any vote below the promise, even if nothing would have been collected. In neighbours 195 of 941 positive promises broke. Controllers refused 61 requests on reputation grounds in 30 games. A controller short on rent may still deal. Bots can also deny token help. Cooperative bots may defect if others have pledged enough and a past betrayer is short or a late purchase is at stake, unless one strike would end the game. Several bots can make the same calculation simultaneously. Memory increased avoidable short months from 9 to 24. Test restricting retaliation to access and tokens before increasing penalties.

## Décor

The 25 standard cards repeat five patterns. The experiment gives each pattern one conditional point, recalculated as the board changes. These are final-board counts including evictions.

| Example | Condition | Active / installed |
|---|---|---:|
| Herb pots | Another player has a piece here | 319 / 529 |
| Copper pans | You own a second piece here | 239 / 581 |
| Tile mural | You own a piece across an edge | 423 / 583 |
| Breakfast bar | You control this room | 328 / 373 |
| Oak table | All slots are occupied | 244 / 294 |

Control is close to automatic for two-slot items. Test requiring a rival in the room as well, with an alternative for two-slot rooms where that is impossible. The mural now rewards building across rooms. Bedroom plants need another owner to score their bonus, which the current bots rarely accommodate because they avoid placements needing resident consent. Five patterns still leave room for more distinct effects. Scoring remains experimental.

## Reproduce

Run from the repository root with a fresh output directory. [Saved results](outputs/keys-v1) include mode, strategy, seat, seed and game digest.

```sh
PYTHONPATH=src python -m mental_rental.territory_trials outputs/keys-repeat 12
PYTHONPATH=src:notebooks python - <<'PY'
from mental_rental.territory_trials import trial
from tabletop import ROOT, record, frames, render
r = trial("neighbours", "minimum", "P3")
steps = frames(r, record(r, 1))
(ROOT / "outputs/Territory.html").write_text(render(r, steps, 1))
PY
```
