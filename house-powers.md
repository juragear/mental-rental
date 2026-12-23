# House powers v1

Open the [offline replay](outputs/House-Powers.html) and choose **House guide**. This game uses all nine room powers. Select installed décor to see whether its bonus is active.

The [scenario](data/scenarios/powers.json) adds 70 furnishings alongside the eight Opportunities. Each copy takes its own ownership token. The two copies of each décor design can both score. A utility works for its owner from the next action after installation. Installation rebates from utilities stop at the price paid. Bonus draws skip empty piles and never trigger another draw bonus. Draw preferences leave unselected cards in place, favour the most matches and break ties by deck order.

## Room powers

Most occupied slots controls the key. Ties suspend it. One key per action and one use per room per month, even after takeover. Use your own key free or pay the controller $1 with permission. Add $1 to the user's reward if their bedroom shares an edge with the powered room. Cash-only offers must benefit the user after the fee. The bathroom can restore access after a broken pledge.

| Room | Power | Effect | Uses |
|---|---|---|---:|
| Master bedroom | Showroom | Get $2 back on an install costing at least $3 before discounts. | 366 |
| Front bedroom | Paper round | Draw a furnishing after an early shift. | 271 |
| Back bedroom | Night owl | Draw an Opportunity after a late shift. | 360 |
| Small bedroom | Safety net | If below rent, collect up to $2 toward the gap based on your starting balance. | 953 |
| Kitchen | Supper club | Work earns you $1 and the poorest other housemate $1. | 708 |
| Living room | Encore | Play a two-token event alone in round one and recover one action. | 706 |
| Bathroom | Clean slate | Clear your rent bluff reputation on your last action. | 76 |
| Laundry | Spin cycle | Draw an extra card from the other deck. | 1049 |
| Garage | Salvage | After installation, draw the first utility among three furnishings, otherwise keep the first. | 787 |

## Décor · two copies each

| ID | Name | Rooms | Price | Slots | Points | Earn one extra point while installed if | Installs |
|---|---|---|---:|---:|---:|---|---:|
| F01 | Monstera | Bedrooms | $1 | 1 | 1 | Your bedroom borders the kitchen. | 88 |
| F02 | Reading lamp | Bedrooms | $2 | 1 | 2 | You have banked a goal. | 76 |
| F03 | Art print | Bedrooms | $3 | 1 | 2 | You own a second copy in any room. | 80 |
| F04 | Woven rug | Bedrooms | $3 | 2 | 3 | At least one slot here is still empty. | 146 |
| F05 | Vintage dresser | Bedrooms | $5 | 2 | 4 | You have three or more installed items. | 92 |
| F11 | Herb pots | Kitchen | $1 | 1 | 1 | You own a piece in the laundry. | 52 |
| F12 | Copper pans | Kitchen | $2 | 1 | 2 | You have another item in this kitchen. | 88 |
| F13 | Tile mural | Kitchen | $3 | 1 | 2 | You own an item one edge away. | 60 |
| F14 | Breakfast bar | Kitchen | $3 | 2 | 3 | Two or more players have pieces here. | 34 |
| F15 | Oak table | Kitchen | $5 | 2 | 4 | You control both kitchen and living room. | 38 |
| F21 | Framed poster | Living room | $1 | 1 | 1 | At least three players have pieces here. | 116 |
| F22 | Floor lamp | Living room | $2 | 1 | 2 | Your bedroom borders this room. | 71 |
| F23 | Record wall | Living room | $3 | 1 | 2 | You own both décor and a utility in this room. | 65 |
| F24 | Plush sofa | Living room | $3 | 2 | 3 | You control this room and share it with a rival. | 100 |
| F25 | Wall tapestry | Living room | $5 | 2 | 4 | Every slot here is filled. | 38 |
| F31 | Enamel sign | Garage | $1 | 1 | 1 | You control at least two communal rooms. | 92 |
| F32 | Tool display | Garage | $2 | 1 | 2 | You own a utility anywhere. | 46 |
| F33 | Neon sign | Garage | $3 | 1 | 2 | This garage borders a rival-controlled room. | 61 |
| F34 | Vintage bike | Garage | $3 | 2 | 3 | You have items in three different rooms. | 81 |
| F35 | Surfboard rack | Garage | $5 | 2 | 4 | You own two or more two-slot items. | 65 |
| F41 | Orchid | Bathroom, Laundry | $1 | 1 | 1 | This is your only piece in this room. | 74 |
| F42 | Linen set | Bathroom, Laundry | $2 | 1 | 2 | You have pieces in both laundry and bathroom. | 104 |
| F43 | Round mirror | Bathroom, Laundry | $3 | 1 | 2 | You control a neighbouring room. | 80 |
| F44 | Vanity unit | Bathroom, Laundry | $3 | 2 | 3 | You have no pieces in your bedroom. | 51 |
| F45 | Mosaic panel | Bathroom, Laundry | $5 | 2 | 4 | You own a piece in the living room and the garage. | 98 |

## Utilities · one copy each

| ID | Name | Rooms | Price | Slots | Points | Effect | Installs |
|---|---|---|---:|---:|---:|---|---:|
| F06 | PC | Bedrooms | $4 | 2 | 0 | Receive $1 before rent. | 22 |
| F07 | Bookshelf | Bedrooms | $3 | 1 | 0 | Opportunity draws favour a two-point goal among the first two cards. | 52 |
| F09 | Writing desk | Bedrooms | $3 | 1 | 0 | Your first-round shift pays $1 more. | 41 |
| F10 | Bedside safe | Bedrooms | $2 | 1 | 0 | Get $1 back on bedroom installs. | 27 |
| F16 | Meal prep station | Kitchen | $4 | 1 | 0 | Draw a furnishing after installing kitchen décor. | 28 |
| F17 | Coffee maker | Kitchen | $3 | 1 | 0 | Choose the coffee shift to earn $1 more. | 24 |
| F18 | Pantry | Kitchen | $3 | 1 | 0 | Furnishing draws favour a utility among the first three cards. | 23 |
| F19 | Recipe file | Kitchen | $2 | 1 | 0 | Receive $1 when you draw an Opportunity. | 25 |
| F20 | Freezer | Kitchen | $4 | 2 | 0 | Earn $2 for playing an event with a helper. | 17 |
| F27 | Projector | Living room | $3 | 2 | 0 | Get $1 for playing an event alone. | 5 |
| F28 | Games console | Living room | $3 | 1 | 0 | Draw an Opportunity after installing décor. | 35 |
| F29 | Noticeboard | Living room | $2 | 1 | 0 | Draw a furnishing when you install a utility. | 29 |
| F30 | Sound system | Living room | $4 | 2 | 0 | Draw a furnishing after playing an event. | 13 |
| F36 | Workbench | Garage | $5 | 2 | 0 | Get $2 back on two-slot installs, up to the price paid. | 28 |
| F38 | Storage rack | Garage | $2 | 1 | 0 | Draws favour a furnishing costing $2 or less among the first three. | 20 |
| F39 | Repair bench | Garage | $4 | 2 | 0 | Get $1 back on challenges. | 28 |
| F47 | Steam iron | Laundry | $2 | 1 | 0 | Get $1 back on one-slot installs. | 67 |
| F48 | Drying rack | Laundry | $3 | 1 | 0 | Receive $1 when you draw a furnishing. | 31 |
| F49 | Bathroom cabinet | Bathroom | $3 | 1 | 0 | Opportunity draws favour a one-token event among the first three. | 3 |
| F50 | Barber chair | Bathroom | $4 | 2 | 0 | Earn $2 extra on a late shift started below your rent reserve. | 30 |

## Trial notes

The [156 games](outputs/house-powers-v1.jsonl) use 12 seeds, 0 through 11. Each seed has one cooperative table plus a minimum payer, builder or leech rotating through the four seats. The lease survived 149 times. Bots bought access 3,166 times. Counts include repeat installations. Utility logs record applicable action triggers, including draws where the preferred card was already on top. The PC pays at rent and appears in the settlement instead.

Meal Prep Station triggered twice in 28 installations. Its owner needs another kitchen item and enough remaining space. Test allowing it to work in adjacent rooms. The eight Opportunities are all dealt at setup, so powers that draw them depend on events being discarded.

## Regenerate the replay

Run from the repository root.

```sh
PYTHONPATH=src:notebooks python - <<'PY'
from tabletop import ROOT, frames, record, render
from mental_rental.model import SCENARIO, load_rules
from mental_rental.experiments import variant
rules = variant(load_rules(scenario=SCENARIO.with_name("powers.json")), "minimum", "P3")
steps = frames(rules, record(rules, 6))
(ROOT / "outputs/House-Powers.html").write_text(render(rules, steps, 6))
PY
```
