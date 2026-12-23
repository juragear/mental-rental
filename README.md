# Mental Rental (`v06.8` — Six Keys)

A semi-cooperative sharehouse board game for **2–4 players** (ages 10+, 30–45 minutes): work together to pay weekly rent so the landlord doesn't evict the house, while bluffing, trading, and racing to hold the most **Room Keys** when the lease ends.

- **2-Page Rulebook (A4):** [Mental-Rental-06.8-Six-Keys-Playtest.pdf](output/pdf/Mental-Rental-06.8-Six-Keys-Playtest.pdf)
- **27-Page Print-and-Play Kit (A4):** [Mental-Rental-06.8-Print-and-Play.pdf](output/pdf/Mental-Rental-06.8-Print-and-Play.pdf) — includes 60 Item Cards, 20 Room Cards (with `MESS!` backs), 6 duplex gold/grey Room Key Tiles, 24 Weekly Event Cards, 4× `0–10` Rent Bid Card decks, `1c`/`5c` Coin bank (`96c` capacity), and 4 foldable Player Screens.

## Current Scope (`v06.8`)

- **Core Loop:** Each game deals **6 face-down Event Cards** from a 24-card deck as the week timer (flip 1 at the start of every week, including Week 1). Each week, players take 2 turns (3 turns in 2P) choosing either **Work** (`+1c`, draw 2) or **Set Up a Room** (play 1–2 matching Item cards onto one open room: 1st card `+3c`, 2nd card `+2c`, 3rd card `0c` + seize the Room Key and flip the room to `MESS!`), followed by **Rent Day**.
- **Room Keys (6):** `Garage` (+1c on Work), `Lounge` (+1 draw on Work), `Garden` (1/wk build from top 3 of discard), `Kitchen` (1/wk swap 1 card for 1 random rival card), `Laundry` (1/wk wild on a single-card play only), `Bathroom` (1/wk pick up & peek 1 face-down Rent Bid card).
- **Hidden Coins & Secret Rent Bids:** Coins (`1c` and `5c` tokens) stay hidden behind full **Player Screens**; Room Keys stay public in front. On Rent Day, everyone locks one `0–10` Rent Bid Card face-down in front of their screen (`10c` max single bid). Short Rent adds `+1 Strike` (3 Strikes = Eviction) plus a `3c` Late Fee (`4c` on Strict Landlord). Highest payer chooses next week's First Player.
- **Endgame & Scaling:** Ending a Rent Day with `3+ Keys` triggers **Move-Out Notice** (next week is Final). On Final Rent Day, if Rent clears, the sole highest payer earns **+1 Landlord's Bonus Key** (ties break by Most Coins Left → Shared Win); if Final Rent falls short, the sole highest payer steals the lease (tie = Eviction). In 4P, the 4th player in Week 1 starts with `4c` (turn-order equalizer). Scales cleanly to **3P** (5 rooms, `8c` rent, `2+` Big Mess) and **2P** (4 rooms, 3 turns/wk, `7c` rent, `2+` Big Mess).

## Active Codebase (`v06.x`)

- `src/mental_rental/six_keys.py` — Typed core engine (`v06.0`–`v06.8` preserved), pure rules, `audit(g)` coin/card conservation checks, and fast bot simulator.
- `src/mental_rental/six_keys_events.py` — 24-card Sharehouse Event Deck (`EV01`–`EV24`, evenly split across Windfalls, House Dilemmas, and Sharehouse Drama).
- `src/mental_rental/six_keys_live.py` — Interactive referee table (`SixKeysTable`) with private-information views, trades, Bathroom peeks, and command tape logging.
- `src/mental_rental/six_keys_batch.py` & `src/mental_rental/six_keys_telemetry.py` — Async mass-playtest harness (seat-rotated personas, legal-move hinting, per-Event-Card balance analytics, and physical tabletop friction tracking).
- `scripts/run_six_keys_api_batch.py` — Standalone CLI runner to execute 30+ parallel AI agent games via the `google-genai` SDK (`GEMINI_API_KEY`).
- `tests/test_six_keys.py` — Unit and multi-version simulation test suite (`v06.1`–`v06.8`).

## Running Simulations & Checks

```sh
# Local lint, typecheck, and test suite
ruff format --check src tests
ruff check src tests
mypy src
pytest -q tests/test_six_keys.py

# Fast 1,000-game deterministic bot balance check
PYTHONPATH=src python3 -c "from mental_rental.six_keys import simulate, audit; [audit(simulate(s)) for s in range(610000, 611000)]; print('1000 games OK')"

# 30-game parallel AI agent batch (requires `pip install -U google-genai` and GEMINI_API_KEY)
python3 scripts/run_six_keys_api_batch.py --games 30 --concurrency 12 --model gemini-3.5-flash-lite
```

---

## Earlier Research Archive (`v01`–`v05.9`)

**[Open Door Flexible $36 · Two-page playtest rules](output/pdf/Mental-Rental-05.9-Open-Door-Flexible-Playtest.pdf)** · [Deck data](outputs/playtests/moving_out/trial-moving-out-05.9-open-door-choice-flat/deck.csv) · [Replay and ratings](outputs/playtests/moving_out/open-door-choice-flat-301122/README.md)

**[Moving Out 05.9 · Endgame experiments](outputs/playtests/moving_out/trial-moving-out-05.9-keys/README.md)** · [Four-agent ratings and replays](outputs/playtests/moving_out/agent-review.md) · [Table rules](outputs/playtests/moving_out/trial-moving-out-05.9-keys/rules.md) · [Keys replay and reviews](outputs/playtests/moving_out/keys-301100/README.md) · [Notice replay and reviews](outputs/playtests/moving_out/notice-301101/README.md) · [Shared quick rules](outputs/playtests/moving_out/trial-moving-out-05.9-shared/table-rules.md)

**[Moving Out 05.8 · Four activities and public cash](outputs/playtests/moving_out/trial-moving-out-05.8-four/README.md)** · [Four-agent ratings](outputs/playtests/moving_out/four-301100/README.md) · [Replay](outputs/playtests/moving_out/four-301100/index.html)

**[Moving Out 05.7 · Five activities and $20](outputs/playtests/moving_out/trial-moving-out-05.7-five/README.md)** · [Four-agent review](outputs/playtests/moving_out/five-301100/README.md) · [Replay](outputs/playtests/moving_out/five-301100/index.html)

**[Moving Out · Four-agent game replay](outputs/playtests/moving_out/live-301100/index.html)** · [Planner and Tier 3 experiments](outputs/playtests/moving_out/planning.md)

**[Moving Out 05.5 · Six rooms and four agent reviews](outputs/playtests/moving_out/trial-moving-out-05.5/README.md)** · [Printable kit](output/pdf/Mental-Rental-Moving-Out.pdf)

**[Moving Out 05.1 · 30 four-player simulations and agent feedback](outputs/playtests/moving_out/trial/README.md)**

**[Double Cross 03 · Printable deck](output/pdf/Mental-Rental-Double-Cross.pdf)** · [Balance study](outputs/playtests/bedroom3/README.md) · [30 replays](outputs/playtests/bedroom3/index.html)

**[Behind Closed Doors 02 · Printable activity deck](output/pdf/Mental-Rental-Activities.pdf)** · [Balance and pacing](outputs/playtests/bedroom2/README.md) · [30 replays](outputs/playtests/bedroom2/index.html) · [Table timer](outputs/playtests/bedroom2/timer.html)

**[Behind Closed Doors · 30 bot games](outputs/playtests/bedroom/index.html)** · [Rules and results](outputs/playtests/bedroom/README.md)

**[Cash or Credit · 30 matched games](outputs/playtests/cash_credit/rematch/index.html)** · [Findings](outputs/playtests/cash_credit/findings.md) · [120 seat reviews](outputs/playtests/cash_credit/rematch/feedback.csv) · [Rules and reproduction](outputs/playtests/cash_credit/README.md)

**[Marketplace · 30 matched games](outputs/playtests/marketplace/index.html)** · [Findings and reproduction](outputs/playtests/marketplace/findings.md) · [120 seat reviews](outputs/playtests/marketplace/feedback.csv)

**[House Rules wage trial · $5, $6 and $8](outputs/playtests/wages/index.html)** · [Findings](outputs/playtests/wages/findings.md) · [240 new seat reviews](outputs/playtests/wages/feedback.csv) · [Rebuild](outputs/playtests/wages/README.md)

**[House Rules 1 · 30 matched games](outputs/playtests/house_rules/results.html)** · [Replay and reactions](outputs/playtests/house_rules/index.html) · [Findings](outputs/playtests/house_rules/findings.md) · [Rules and reproduction](outputs/playtests/house_rules/README.md)

**[Mental Rental v1.0.0-playtest.1](releases/v1.0.0-playtest.1/README.md)** · Frozen Icon 1 · [Print the four-player rules](releases/v1.0.0-playtest.1/Mental-Rental-Rules.pdf) · Two A4 pages, double-sided

**[Last Call · Four-player playtest](outputs/playtests/plus/welcome.html)** · [Print the game](output/pdf/Mental-Rental-Plus-One-14.pdf) · [Play the Kitchen deal](http://127.0.0.1:18754/) · [All four reactions](outputs/playtests/plus/housebook.html#lastcall-20) · [Compare results](outputs/playtests/plus/scoreboard.csv)

**[Open Floor · Four-player auction](outputs/playtests/plus/README.md)** · [Print Open Floor](output/pdf/Mental-Rental-Plus-One-10.pdf) · [Local table](http://127.0.0.1:18751/) · [Offline kit for both versions](outputs/playtests/plus/Mental-Rental-Open-Floor.zip) · [Watch a four-way tie](outputs/playtests/plus/floor/index.html#1-40)

[Play the last turn](outputs/playtests/plus/the-chair.html) · [30 fresh games and player feedback](outputs/playtests/plus/housebook.html#market-1) · [Duet print kit](output/pdf/Mental-Rental-Plus-One-09.pdf)

**[Mental Rental · Table notes](outputs/playtests/plus/housebook.html)** · [Design journal](outputs/playtests/plus/development.md) · [Experiment methods](outputs/playtests/plus/README.md) · [Open House rules and print kit](output/pdf/Mental-Rental-Plus-One-08.pdf) · [Local Open House game](http://127.0.0.1:18749/)

**[Plus One · Compare 30 matched deals](outputs/playtests/plus/index.html)** · [Playtest kit](output/pdf/Mental-Rental-Plus-One.pdf) · [Edition 05 replays](outputs/playtests/plus/matched/index.html) · [Findings and methods](outputs/playtests/plus/README.md) · [All 120 rematch debriefs](outputs/playtests/plus/matched/ratings.csv)

**[Initiative 1 · Who pays to go first?](outputs/playtests/initiative/index.html)** · Ten fresh games · [Rent, bluffing and turn order](outputs/playtests/initiative/README.md) · [All 40 debriefs](outputs/playtests/initiative/ratings.csv)

**[20 VP in ten weeks · Ten matched games](outputs/playtests/ten20/index.html)** · [Eviction, turn order and trading](outputs/playtests/ten20/README.md) · [40 seat debriefs](outputs/playtests/ten20/ratings.csv)

**[20 VP pilot](outputs/playtests/weeks20/weeks20-4h.html)** · One four-player rematch · [Rent and agent feedback](outputs/playtests/weeks20/README.md)

**[Weeks 1 · Race to 15 VP in ten weeks](outputs/playtests/weeks/index.html)** · Two four-player replays · [AI feedback](outputs/playtests/weeks/ratings.csv) · [Results and methods](outputs/playtests/weeks/README.md)

**[Social 7 · Bookshelf, Reading lamp and Photo booth](outputs/playtests/social/index.html)** · Ten matched pairs of games with seven-card hands · [Compare 75 cards](outputs/playtests/social/balance.csv) · [Agent feedback](outputs/playtests/social/ratings.csv) · [Rebuild](outputs/playtests/social/README.md)

**[Seven cards at the end of your own turn](outputs/playtests/hand7/index.html)** · One four-player rematch of deal B · [Watch the $2 dresser sale](outputs/playtests/hand7/hand7-4b.html#move=71) · [Player comments](outputs/playtests/hand7/ratings.csv) · [Card usage](outputs/playtests/hand7/impact.csv) · [Rebuild](outputs/playtests/hand7/README.md)

**[Five-card hand experiment](outputs/playtests/hand5/index.html)** · Ten four-player rematches · [Agent feedback](outputs/playtests/hand5/ratings.csv) · [Card usage and discards](outputs/playtests/hand5/catalogue.csv) · [Download the offline study](outputs/playtests/hand5/Mental-Rental-Hand-Five.zip)

**[Playtest upkeep and manual score track](outputs/playtests/upkeep/index.html)** · [75-card catalogue](outputs/playtests/upkeep/cards.html) · [Findings](outputs/playtests/upkeep/Findings.md) · [Methods and reproduction](outputs/playtests/upkeep/README.md)

**[Two, three and four players](outputs/playtests/v1.0.0-playtest.1/index.html)** · [Playtest notes and methods](outputs/playtests/v1.0.0-playtest.1/README.md) · [Agent ratings](outputs/playtests/v1.0.0-playtest.1/ratings.csv)

**Printed support rewards** · [What changed and how the players felt](outputs/cards/open/communal/company/links/icons/README.md) · [The $3 choice that saved the lease](outputs/cards/open/communal/company/agents/house-icon.html#step=91) · [The bathroom standoff](outputs/cards/open/communal/company/agents/house-fresh.html#step=78)

**How often did the housemates rebuild?** · [Two matched games and player feedback](outputs/cards/open/communal/company/links/pairs/README.md) · [All effects](outputs/cards/open/communal/company/agents/house-pairs.html) · [One effect plus points](outputs/cards/open/communal/company/agents/house-bonus.html)

**Adaptive 1 · the same four housemates and deal** · [Watch the rematch](outputs/cards/open/communal/company/agents/flatmates-rematch.html) · [The Mirror bargain](outputs/cards/open/communal/company/agents/flatmates-rematch.html#step=46) · [Comparison, player feedback and Mirror stress test](outputs/cards/open/communal/company/links/adaptive/README.md)

**Variety 1 · four housemates** · [Watch the game](outputs/cards/open/communal/company/agents/flatmates.html) · [The Orchid exchange](outputs/cards/open/communal/company/agents/flatmates.html#step=69) · [Results and reproduction](outputs/cards/open/communal/company/links/variety/README.md) · [75 cards](card-variety-v1.md)

**Changing your bedroom mid-turn** · [Two experiments and six timed games](outputs/cards/open/communal/company/links/flex/README.md) · [The last Kitchen spot](outputs/cards/open/communal/company/agents/tradein-one.html#step=72) · [57,600 matched bot games](outputs/cards/open/communal/company/links/flex/summary.md)

**Does aggression pay?** · [19,200 games and paired replays](outputs/cards/open/communal/company/links/mix/README.md) · [One aggressive agent](outputs/cards/open/communal/company/agents/cedar.html#step=31) · [Three aggressive agents](outputs/cards/open/communal/company/agents/maple.html#step=97)

**Links 2 · complementary effects** · [Two trades, one lamp](outputs/cards/open/communal/company/links/Watch.html#step=47) · [The coffee maker takeover](outputs/cards/open/communal/company/links/Rivals.html#step=101) · [Cards, bot tactics and reproduction](outputs/cards/open/communal/company/links/README.md) · [Matched results](outputs/cards/open/communal/company/links/lean/summary.md)

**Company · separate card experiment** · [Watch the four agents](outputs/cards/open/communal/company/agents/Watch.html) · [Replay controls and live observer](notebooks/agent_watch/README.md) · [Four agents and the last dollar](outputs/cards/open/communal/company/agents/game.md) · [Money and negotiation](outputs/cards/open/communal/company/seats/money.md) · [P3 and P4 win rates](outputs/cards/open/communal/company/seats/results.md) · [The living room bluff](outputs/cards/open/communal/company/party.md) · [Negotiation and solo wins](outputs/cards/open/communal/company/results.md) · [Betrayals and card effects](outputs/cards/open/communal/company/promises.md) · [Reproduce](outputs/cards/open/communal/company/README.md)

**Room negotiations · bot experiment** · [Four paired replays](outputs/cards/open/communal/access_v2/examples.md) · [Win rates](outputs/cards/open/communal/access_v2/results.md) · [Deal outcomes and kitchen trial](outputs/cards/open/communal/access_v2/evidence.md) · [Reproduce](outputs/cards/open/communal/access_v2/README.md)

**Communal · current playtest** · [Two recorded deals and live play](outputs/cards/open/communal/Play.html) · [Card changes and reproduction](outputs/cards/open/communal/README.md) · [Matched simulations](outputs/cards/open/communal/results.md) · [Independent audit](outputs/cards/open/communal/audit.md)

**Bedrooms · earlier playtest** · [Kitchen decision and full replay](outputs/cards/open/Play.html) · [Local play and rules](outputs/cards/open/README.md) · [A4 mat](outputs/cards/open/BedroomsMat.html) · [Seat comparison](outputs/cards/open/seats.md) · [Private scoring](outputs/cards/open/coffee.md)

**Who owns the furniture?** · [Five sales in one kitchen](outputs/cards/ownership/kitchen.html) · [Ownership, space and withholding](outputs/cards/ownership/README.md) · [Audit physical moves](outputs/cards/ownership/churn.md)

**What makes withholding pay?** · [Compare eleven changes](outputs/cards/hoarding/findings.html) · [Results and assumptions](outputs/cards/hoarding/README.md) · [Audit unused cards](outputs/cards/hoarding/stock.md)

**Furnishings v2 experiment** · [Three revised effects and matched results](outputs/cards/refit/README.md) · [Card usage](outputs/cards/refit/cards.csv) · [Reproduce](outputs/cards/refit/reproduce.sh)

**Furnishings v1 experiment** · [Review all 45 designs](outputs/cards/deck.html) · [Results and rules](outputs/cards/README.md) · [Print the 65-card trial](output/pdf/Mental-Rental-furnishings-65.pdf) · [Reproduce](outputs/cards/reproduce.sh)

**Bluffing experiment** · [Results](outputs/table/v4/outstanding/bluffs/Findings.md) · [Watch P3 call a bluff](outputs/table/v4/outstanding/bluffs/solo.html#308) · [Same offer without learning](outputs/table/v4/outstanding/bluffs/trust.html#308) · [Commands and methods](outputs/table/v4/outstanding/bluffs/Reproduce.md)

With strategy seats and `--seller-mix PPPP`, add `--bluff-seats 4` for P4 or `--bluff-seats 1234` for everyone. Choose `--bluff-response learn`, `trust` or `call`. Add `--market-only` to keep ordinary rent decisions. These switches leave the lease and scoring rules alone.

**Outstanding rent experiment** · [Matched results](outputs/table/v4/outstanding/Findings.md) · [Watch a $52 final payment](outputs/table/v4/outstanding/watch/Delay.html#538) · [Compare both leases](outputs/table/v4/outstanding/watch/Compare.html) · [Reproduce](outputs/table/v4/outstanding/Reproduce.md)

Add `--outstanding` to a `--v4` or `--house` run to carry unpaid rent into the next bill. Default shares stay fixed. Missed bills block goals and early victory. Debt remaining after month 12 evicts everyone. Omitting the switch preserves strikes.

**Market stress tests** · [Interactive comparison](outputs/table/v4/strategy-lab/ml/sellers/counters/stress/Market.html) · [Findings and uncertainties](outputs/table/v4/strategy-lab/ml/sellers/counters/stress/Findings.md) · [Follow a storage rack](outputs/table/v4/strategy-lab/ml/sellers/counters/stress/offer.html#362) · [Reproduce the results](outputs/table/v4/strategy-lab/ml/sellers/counters/stress/Reproduce.md)

**Can players counter withholding?** · [Results and limits](outputs/table/v4/strategy-lab/ml/sellers/counters/Findings.md) · [Watch the retrained seller](outputs/table/v4/strategy-lab/ml/sellers/counters/Learned.html#296) · [Reproduce](outputs/table/v4/strategy-lab/ml/sellers/counters/Reproduce.md)

Try `PYTHONPATH=src python -m mental_rental --v4 --strategies builder broker balanced opportunist --seller-mix PHPP --seed 530047`. Replace `PHPP` with `RHRR` for reciprocal sellers or `AHAA` for a prearranged group. P2 keeps furniture in all three. `LLLL` uses four retrained sellers. These opt-in settings only change the bots.

**Learning to sell furniture** · [Matched results](outputs/table/v4/strategy-lab/ml/sellers/Findings.md) · [Inspect a $4 Broker offer](outputs/table/v4/strategy-lab/ml/sellers/Tabletop.html#41) · [Train or verify](outputs/table/v4/strategy-lab/ml/sellers/Reproduce.md)

Try `PYTHONPATH=src python -m mental_rental --v4 --strategies controller builder broker balanced --buyer-pricing --ml-buyers P1 P2 P3 P4 --ml-sellers P1 P2 P3 P4 --pricing-only --seed 32000`. Remove `--pricing-only` to try the cautious seller that predicts its own win change. Both experiments are optional.

**Learning to buy furniture** · [Results](outputs/table/v4/strategy-lab/ml/Findings.md) · [Watch the broker](outputs/table/v4/strategy-lab/ml/Tabletop.html#385) · [Train or verify](outputs/table/v4/strategy-lab/ml/Reproduce.md)

Try `PYTHONPATH=src python -m mental_rental --v4 --strategies controller balanced broker builder --buyer-pricing --ml-buyers P3 --seed 32000`. Only P3 uses the learned buy-or-pass estimate. Omit `--ml-buyers P3` to compare the same table with the original buyers. The game runs locally with no ML library required. Training uses NumPy.

**Furniture pricing experiment** · [Results and purchase tracing](outputs/table/v4/strategy-lab/pricing/Findings.md) · [Original $2 offer](outputs/table/v4/strategy-lab/pricing/Before.html#18) · [Revised $3 offer](outputs/table/v4/strategy-lab/pricing/Tabletop.html#18) · [Reproduce](outputs/table/v4/strategy-lab/pricing/Reproduce.md)

Add `--buyer-pricing` to a strategy lab command to try the new seller estimates on either edition. For the dresser deal, run `PYTHONPATH=src python -m mental_rental --v4 --strategies builder balanced controller broker --buyer-pricing --seed 17003`. The default policy and game rules are unchanged.

**Strategy lab** · [Six strategies and paired comparisons](outputs/table/v4/strategy-lab/Findings.md) · [Short player rules](outputs/table/v4/strategy-lab/Rules.md) · [Replay the bookshelf deal](outputs/table/v4/strategy-lab/Tabletop.html#398) · [Reproduce the runs](outputs/table/v4/strategy-lab/Reproduce.md)

Try `PYTHONPATH=src python -m mental_rental --v4 --strategies balanced controller builder broker --seed 17000`. Change the four seat names or swap `--v4` for `--house` to compare editions. The [profiles](data/bots/strategies-v1.json) set priorities for a shared planner. The new saver can sell or use a card. The original passive bot is still available below.

**Opportunity strategies** · [Three approaches to holding cards](outputs/table/v4/adaptive/strategies/Findings.md) · [Watch Hotel laundry change hands](outputs/table/v4/adaptive/Resale.html#205) · [Reproduce the comparisons](outputs/table/v4/adaptive/strategies/Reproduce.md)

Run `PYTHONPATH=src python -m mental_rental --v4 --adaptive --opportunity-bots passive withhold speculate planner --seed 16500` to seat all three saver strategies with a regular planner. The existing v4 defaults and physical rules are unchanged.

**Adaptive v4 bots** · [Head-to-head and fun gaps](outputs/table/v4/adaptive/Findings.md) · [Watch a broken promise](outputs/table/v4/adaptive/LastDollar.html#404) · [Watch a room refusal](outputs/table/v4/adaptive/Tabletop.html#194) · [Reproduce the tests](outputs/table/v4/adaptive/Reproduce.md)

Run `PYTHONPATH=src python -m mental_rental --v4 --adaptive --seed 12800` to try the new planners. Omit `--adaptive` for the original v4 bots. In Python, `mental_rental.social.upgrade(rules, ["P1", "P3"])` returns a v4 configuration with just those planning seats upgraded. The game ledger records the policy version and seats.

**Tabletop experiment v4** · [Playtest findings and fun gaps](outputs/table/v4/Findings.md) · [Watch a $1 deal](outputs/table/v4/Tabletop.html#42) · [Two A4 pages of rules](outputs/table/v4/book/output/pdf/Mental-Rental.pdf) · [Print the 80 cards](outputs/table/v4/Cards.html) · [Reproduce the comparisons](outputs/table/v4/Reproduce.md)

Run `PYTHONPATH=src python -m mental_rental --v4 --seed 12800` for four planners. The [v4 experiment](data/scenarios/flatmates.json) lets bots offer cash for space, bases room wages on occupied slots, opens up the rent rescue and tests two higher shared payouts. The replay seats a leech, controller and builder with a planner. Keep using `--house` to compare v3.

**Tabletop playtest v3** · [Watch a Garage counteroffer](outputs/table/v3/Tabletop.html#39) · [Two A4 pages of rules](outputs/table/v3/book/output/pdf/Mental-Rental.pdf) · [Print all 80 cards](outputs/table/v3/Cards.html) · [13,800 matched games](outputs/table/v3/Findings.md) · [Reproduce the checks](outputs/table/v3/Reproduce.md)

Run `PYTHONPATH=src python -m mental_rental --house --seed 12800` for four cooperative planners with haggling. The offline replay uses a mixed table on that seed. [This experiment](data/scenarios/house.json) keeps the same pieces. Selling furniture packs it up, incoming Opportunities at rent wait until next month, and spent Opportunities stay out. All five shared rooms have three slots. Work covers an $8 default share of the $32 bill. The group can still negotiate any split. Print on A4 at 100% with headers and footers off.

**Stress tests v2** · [13,800 games and the biggest risks](outputs/table/stress-v2/Findings.md) · [Replay the $1 eviction](outputs/table/stress-v2/Risk.html#155) · [Same deal with rent covered](outputs/table/stress-v2/Cover.html#155) · [Reproduce the checks](outputs/table/stress-v2/Reproduce.md)

**Tabletop playtest v2** · [Animated lease](outputs/table/Tabletop.html) · [Two A4 pages of rules](outputs/table/book/output/pdf/Mental-Rental.pdf) · [Printable cards](outputs/table/Cards.html) · [Findings](outputs/table/Findings.md) · [Reproduce the trials](outputs/table/Reproduce.md)

Run `PYTHONPATH=src python -m mental_rental --table --haggle --seed 2899` for cooperative planners who can leave room to negotiate. Omit `--haggle` for direct asking prices. The replay uses four different styles. The [table scenario](data/scenarios/table.json) keeps the same pieces and adds one furnishing to each opening hand, adjusts prices and lets the person playing House party or Water rebate share the payout. Open the HTML files offline. Print the card faces on A4 at 100% with headers and footers off.

**Four-player playtest edition** · [Two-page A4 rulebook](outputs/balance/book/output/pdf/Mental-Rental.pdf) · [Results and limitations](outputs/balance/Findings.md) · [Tuning data](data/scenarios/balance.json)

Run `PYTHONPATH=src python -m mental_rental --balanced --seed 3300` locally. The default table has four cooperative planners. For the strategy matchup, controls and replay instructions see [the experiment notes](outputs/balance/Findings.md). You can verify the saved example with `PYTHONPATH=src python -m mental_rental --balanced --replay outputs/balance/example.jsonl`. This edition keeps the existing pieces, shuffles all ten Opportunities, deals two Furnishings and one Opportunity apiece and tests a $28 bill with $5 ordinary work, $10 room shifts and a 20 VP target. `--balanced` selects this experiment. It makes no claim of mathematical parity.

Run the **40/40/20 experiment** with `PYTHONPATH=src python -m mental_rental --combos --target 20 --seed 204`. Trades are open to any seats during actions and before rent. Omit `--target` to play the full lease or add `--turn-trading` for the earlier active-seat sale policy. [Watch a $2 counteroffer](outputs/combos-v1/Counteroffer.html#83), [inspect a three-card combo](outputs/combos-v1/Triple.html#148) or [read the results and evidence](outputs/combos-v1/Findings.md). Tune [combos.json](data/scenarios/combos.json). Run `python outputs/powers-review/check_table.py` to recount saved outcomes without importing the simulator.

Try the separate **Elegant** experiment with `PYTHONPATH=src python -m mental_rental --elegant --seed 25`. [Read the matched results](outputs/elegant-v1/Findings.md), [watch P1 break a promise](outputs/elegant-v1/Betrayal.html#109) or [see what happens if P1 pays](outputs/elegant-v1/Honest-P1.html#109). The replays put a minimum payer in P1. The CLI defaults to four cooperative planners. Tune shared shifts and amenity points in [elegant.json](data/scenarios/elegant.json). Existing scenarios remain available.

The jobs bots now price contracts for future points, room access and rent. [See the pricing and lease trials](outputs/jobs-v2/Findings.md) or [watch a counteroffer](outputs/jobs-v2/Pricing.html#27). Add `--old-pricing` to reproduce the original jobs policy. Try `--jobs --lease-trial renewal` to test a final-quarter inspection, with optional `--risk-spare` for less cautious voters. Default lease rules are unchanged.

Try the optional **Side hustles** experiment with `PYTHONPATH=src python -m mental_rental --jobs --seed 14`. [Watch the garage negotiation](outputs/Side-Hustles.html#39) or [compare the 6,400 simulations](outputs/jobs-v1/Findings.md). Edit [jobs.json](data/scenarios/jobs.json) to tune the wage, shifts, contract payouts and fee ceiling. The original planner remains available below.

Run `PYTHONPATH=src python -m mental_rental --planner --seed 18` for House Powers with planning bots. [Watch a replay with a minimum payer](outputs/Planner-18.html) or [compare the matched trials](outputs/powers-review/Planner.md). Use `mental_rental.social.planners(rules, seats)` to enable the new policy for selected seats. Omitting the seat list enables it for all four.

Try [House powers](house-powers.md) for the 70-card furnishing deck, room abilities, trial counts and replay instructions. Open **House guide** in the [offline game](outputs/House-Powers.html) to browse the cards and rooms.

Open [First Lease](notebooks/First_Lease.ipynb) with Python (ml_env) and choose Run All. Change seed or wage in the first cell. Change month in the turn viewer to inspect any completed settlement. Restart the kernel after package edits.

From this directory with Python 3.12 or newer, the headless run uses the standard library.

```sh
PYTHONPATH=src python -m mental_rental --seed 42
PYTHONPATH=src python -m mental_rental --seed 42 --wage 1
```

The [Phase 1 scenario](data/scenarios/phase1.json) selects 29 Furnishings and 8 Opportunities from the [experimental edition](data/rulesets/mental_rental_ruleset.json). Eight starting Opportunities exhaust that pile until an event is discarded. The run manifest lists every excluded definition. Unsupported selected operations raise an error. The workbook remains the earlier design reference.

All four seats use the same deterministic rent-first policy. It handles personal income and installation decisions, prioritises printed points and avoids moves requiring agreement. It takes Payday when available after checking installations, otherwise saves for an item or draws. It banks the highest eligible goal on a paid month. The engine also accepts manual placement approvals, challenges, event targets and free reclaims. Movement, shared event funding, negotiation and other card families are outside this fixture. Use the replay notebook or the ledger option below to save a run.

[Phase 0](phase-0/README.md) records the original audit and design backlog. Its coverage report is a pre-implementation snapshot. The local prototype also covers negotiation and tabletop replay. This local folder was created separately from the earlier GitHub scaffold.

## Secret commitments

Open [Secret Commitments](notebooks/Secret_Commitments.ipynb) or read the [playtest findings](playtest-findings.md). The original scenarios are unchanged. Use `PYTHONPATH=src python -m mental_rental --secret --seed 42` to run the cooperative profile. Set a challenger in the notebook to see a betrayal. The example starts with the minimum payer in P3, seed 2. Use Jump to and select the month-three secret vote.

## Default rent experiment

[Negotiations](notebooks/Negotiations.ipynb) uses [default rent](data/scenarios/default_rent.json) with fallback decisions enabled. Without a deal the landlord collects up to $6 per person from available balances including pre-rent income. Only explicit extra contributions cover unpaid shares. Unanimous deals replace this split. A rejected trade transfers nothing. A remaining shortfall triggers one household strike.

Use `python -m mental_rental --default-rent` with PYTHONPATH=src. For matched trials use `python -m mental_rental.experiments outputs/new-trials --seeds 32 --mode default`. Mode `legacy` reproduces the prior rules. Mode `unchanged` adds the collection rule while retaining bots that always consent. Mode `default` additionally lets a non-proposer decline a trade-free plan when the fallback with cooperative gap coverage costs them less or could reduce a shortfall. Helpers can decline extra payments using their existing budgets. This is an experimental bot decision, separate from the landlord rule.

The previous batch is in outputs/stress-v3. The matched unchanged and fallback-aware runs are in outputs/default-v1 and outputs/default-v3. The comparison CSV pairs games by seed, strategy and seat. The older Tabletop files replay the original rules. Default files use the new rule.

## Original shared rent playtest

The [original household experiment](data/scenarios/household.json) requires agreement. Each player budgets roughly a quarter of the $24 bill. Only the pooled payment matters. At the end of round two the first proposer rotates, everyone may revise the split and all four must sign the same terms. The simulation starts from affordable equal shares and asks players with spare cash to cover gaps. A player short on rent may offer a held furnishing in the same agreement. The full payment and any agreed hand or cash transfers settle together. One short month costs one strike. Contributions do not persist.

The two monthly turns are action tokens. Opportunity event sides use one or two tokens instead of the workbook dollar costs. The acting player must spend at least one, helpers may each spend one with consent and a player who has used both passes. Unused actions reset at month end. The scoring side of the card still works as before. These are experimental assumptions.

```sh
PYTHONPATH=src python -m mental_rental --household --seed 42
PYTHONPATH=src python -m mental_rental.experiments outputs/fresh --seeds 32 --mode legacy
```

Use a new destination. The reviewed batch lives in `outputs/stress-v3`. The notebook can replay any row by setting seed, policy and seat. Each seed uses the same initial order, hands and room assignments for 32 configurations. Experiments use the reduced 29 furnishing and 8 Opportunity definitions. The opening deal exhausts the Opportunity pile until discards become available.

| Policy | Behaviour |
| --- | --- |
| baseline | All four coordinate rent and request token help for selected events. |
| minimum | One player offers only the residual bill after exhausting everybody else's cash, down to zero. |
| resistance | Same payer. Others cap additional voluntary support at $1 above their default affordable split. The payer covers an avoidable gap. |
| freeloader | Refuses every rent contribution regardless of strikes. |
| hoarder | Draws while possible, keeps action tokens and initiates no ordinary sales. |
| leech | Requests help for events but declines requests from others. |
| builder | Installs the highest printed points available before budgeting for rent. |
| random | Chooses a seeded random solo primary. Rent and ordinary sale responses use the shared policies. |
| no_sales, no_counters, no_pooling | Controls disable ordinary sale proposals, price revisions or joint event requests respectively. Rent is still negotiated. |

Each challenger replaces one cooperative player in each of four seats per seed. Game and player tables join on game ID. The game win column is the challenger win indicator and only applies to challenger rows. Survival always uses all games. Player rent is cumulative through the end of play, including early eviction. Check the manifest JSONL for the exact strategies, seed, weights and exclusions. The bot responses during rent model willingness to cover the shortfall. The tabletop rules do not compel anyone to do so.

## Phase 3 tabletop

Open [Negotiations](notebooks/Negotiations.ipynb) in ml_env and run all cells. Open `outputs/Tabletop-42.html` locally for the full board. These two views contain private data. The 3×3 board deals nine face-down room tiles and flips them at startup. Replay setup repeats the shuffle for this seed. The layout is cosmetic. House chat generates dialogue from recorded decisions, with messages visible up to the selected step. Space starts or pauses playback. The arrows step through decisions. Select a ✓ deal to watch a successful trade from its opening offer. Expand **Why?** for each estimate. A direct link ending in `#58` starts at event 58.

The [Phase 3 scenario](data/scenarios/phase3.json) adds a limited hand-sale strategy before primary actions. Buyers can counter. A signed deal settles before play resumes. The manual Python protocol also supports multiple parties, installed ownership, final rent and room assignments, and current-turn coffee maker access. Bots only propose cash for held furnishings. Each bot sees its own cards, public balances, capacity and disclosed terms. The analysis view reveals all hands.

The provisional weights were tuned on seed 42 to demonstrate several response types. Use different seeds to assess balance. Item estimates credit potential income, printed points and goal fit, discount space, alternative cards and half the install cost, and floor at zero. They do not predict installation or earnings. Each dollar of rent shortfall adds a penalty. An accepted offer alone leaves both balances unchanged. Only the commit moves pieces.

```sh
PYTHONPATH=src python -m mental_rental --negotiate --seed 42 --ledger outputs/market.jsonl
PYTHONPATH=src python -m mental_rental --negotiate --replay outputs/market.jsonl
```

## Inspect a recorded game

Open [Replay](notebooks/Replay.ipynb) with ml_env and run all cells to initialise the Python variables. The saved controls also work directly in a trusted notebook. Play or step through turns, change the player detail column or jump to a month. The event number in the viewer is the inclusive sequence for the transaction inspector. The viewer advances across completed turns and rent collections. The table includes intermediate evaluations, selections and attempts as well.

The notebook reuses the file for the chosen seed, configuration and edition. Each recording includes the full private research history. Use a fresh filename to record a new run from the shell.

```sh
PYTHONPATH=src python -m mental_rental --seed 42 --ledger outputs/example.jsonl
PYTHONPATH=src python -m mental_rental --replay outputs/example.jsonl
PYTHONPATH=src python -m mental_rental --replay outputs/example.jsonl --through 34
```

Supply the same wage override when replaying a variant. The first line pins the manifest, setup and random cursors. Each commit stores ordered state changes, transaction facts, and the before and after hashes. Diagnostic entries preserve the state hash. The previous event digest links each record to its predecessor. Replay checks the closure unless a prefix is requested.

If recording stops, keep the original file and verify up to the last intact commit with `history = replay(path, rules, through=sequence)`. Use `resume(rules, path, history.snapshot(sequence), new_path)` to continue into a fresh file. Resume verifies the snapshot against the recorded prefix and runs the policy for the remaining turns. Pure replay reads recorded changes without policy or RNG calls.

## Local checks

Use the development tools from the base Conda environment. The notebook uses ml_env with pandas, Matplotlib and IPython.

```sh
ruff format --check src tests
ruff check src tests
mypy src
pytest -q
```
