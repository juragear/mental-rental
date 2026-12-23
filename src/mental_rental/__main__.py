from .pricing_policy import upgrade_pricing
from .learned_market import enable_buyers, load_model
from .learned_seller import enable_sellers, load_seller
from .adaptive_seller import lineup, valid_mix
from .profiles import assign, PRESETS
from .model import read
from .table import flatmates, house, table
from .balance import balanced
from .combos import combos
from .elegant import elegant
from .jobs import jobs
from .lease import TRIALS, trial, outstanding
from .bluffing import configure as bluff_policy
from .social import planners, upgrade
from .opportunity_bots import strategies
import argparse
from pathlib import Path
from .ledger import replay
from .model import Rules, load_rules, SCENARIO
from .simulation import simulate, results


def policy_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--bluff-seats",
        metavar="1234",
        help="Seat digits using strategic bluffs with --seller-mix",
    )
    parser.add_argument("--bluff-response", choices=("trust", "learn", "call"))
    parser.add_argument(
        "--market-only",
        action="store_true",
        help="Leave rent behavior alone in a bluff experiment",
    )
    parser.add_argument(
        "--outstanding",
        action="store_true",
        help="Carry unpaid rent to the next bill with --house or --v4",
    )
    parser.add_argument(
        "--pricing-only",
        action="store_true",
        help="Use seller-v1 for buyer response forecasts and retain strategic card values",
    )
    parser.add_argument(
        "--ml-sellers",
        nargs="+",
        choices=("P1", "P2", "P3", "P4"),
        help="Let these strategy seats set furniture prices and answer counters with seller-v1",
    )
    parser.add_argument(
        "--buyer-model",
        choices=("buyer-v1", "buyer-v2", "buyer-v3"),
        help="Use observed offers (v1), varied prices (v2) or consistent price preferences (v3, default)",
    )
    parser.add_argument(
        "--ml-buyers",
        nargs="+",
        choices=("P1", "P2", "P3", "P4"),
        help="Use the experimental learned buy/pass policy at these strategy seats",
    )
    parser.add_argument(
        "--buyer-pricing",
        action="store_true",
        help="Estimate buyer surplus for furniture offers with --strategies",
    )
    parser.add_argument(
        "--strategies",
        nargs=4,
        metavar="STYLE",
        help="Strategies for P1-P4 on --house or --v4: " + ", ".join(read(PRESETS)),
    )
    parser.add_argument(
        "--opportunity-bots",
        nargs=4,
        choices=("planner", "passive", "withhold", "speculate"),
        help="Choose Opportunity strategies for P1 through P4 on adaptive v4",
    )


def table_arguments(parser: argparse.ArgumentParser) -> None:
    policy_arguments(parser)
    parser.add_argument(
        "--adaptive", action="store_true", help="Upgrade the v4 bots to planner-v2"
    )
    parser.add_argument("--v4", action="store_true", help="Flatmates playtest")
    parser.add_argument(
        "--house", action="store_true", help="Tabletop v3 with haggling"
    )
    parser.add_argument(
        "--haggle",
        action="store_true",
        help="Let table bots leave room for profitable counters",
    )
    parser.add_argument(
        "--table", action="store_true", help="Tabletop playtest edition"
    )
    parser.add_argument(
        "--balanced",
        action="store_true",
        help="Four-player playtest edition with public-demand planner",
    )


def arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--seller-mix",
        metavar="PHRL",
        help="P1 to P4 sellers with --strategies. P prices, H holds, R reciprocates, L learns, A trades inside a group, F silently withholds inside that group, D opts out of furniture trading. Includes buyer-v3 for every seat.",
    )
    table_arguments(parser)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--wage", type=int)
    parser.add_argument(
        "--turn-trading",
        action="store_true",
        help="Reproduce the original active-seat-only Combo trials",
    )
    parser.add_argument(
        "--target", type=int, help="Win at this many points after paid rent"
    )
    parser.add_argument(
        "--combos", action="store_true", help="Elegant with 40/40/20 Opportunity costs"
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--ledger", type=Path)
    output.add_argument("--replay", type=Path)
    parser.add_argument("--through", type=int)
    parser.add_argument("--negotiate", action="store_true")
    parser.add_argument("--household", action="store_true")
    parser.add_argument("--default-rent", action="store_true")
    parser.add_argument("--secret", action="store_true")
    parser.add_argument(
        "--planner",
        action="store_true",
        help="House powers with three-turn planning bots",
    )
    parser.add_argument(
        "--elegant",
        action="store_true",
        help="Printed furnishings and one shared-room power",
    )
    parser.add_argument(
        "--jobs", action="store_true", help="Side hustles with planning bots"
    )
    parser.add_argument(
        "--old-pricing",
        action="store_true",
        help="Use legacy job card valuations with --jobs",
    )
    parser.add_argument(
        "--lease-trial", choices=TRIALS, help="Optional eviction trial with --jobs"
    )
    parser.add_argument(
        "--risk-spare",
        action="store_true",
        help="Test players relying on excess pledges even on final warning",
    )
    return parser


def check_strategy_options(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> None:
    mix = args.seller_mix
    if mix is not None:
        if not valid_mix(mix):
            parser.error(
                "Use four codes from PHRLDA with at most one D and no lone A, or a permutation of AAFH"
            )
        if (
            not args.strategies
            or args.ml_buyers
            or args.ml_sellers
            or args.buyer_model
            or args.pricing_only
        ):
            parser.error(
                "Use --seller-mix with --strategies and no other model selections"
            )
    if (args.buyer_pricing or args.ml_buyers) and not args.strategies:
        parser.error("--buyer-pricing and --ml-buyers require --strategies")
    if args.ml_buyers and len(set(args.ml_buyers)) != len(args.ml_buyers):
        parser.error("Each learned buyer seat must be unique")
    if args.buyer_model and not args.ml_buyers:
        parser.error("Choose the seats with --ml-buyers")
    if args.pricing_only and not args.ml_sellers:
        parser.error("--pricing-only requires --ml-sellers")
    if args.ml_sellers:
        if not args.buyer_pricing:
            parser.error("--ml-sellers requires --buyer-pricing")
        if len(set(args.ml_sellers)) != len(args.ml_sellers):
            parser.error("Each learned seller seat must be unique")
    if args.strategies:
        if not (args.house or args.v4) or args.opportunity_bots or args.adaptive:
            parser.error("Use --strategies with --house or --v4 alone")
        if set(args.strategies).difference(read(PRESETS)):
            parser.error("Unknown strategy. Choose from " + ", ".join(read(PRESETS)))


def check_selection(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    check_strategy_options(parser, args)
    if args.outstanding and not (args.house or args.v4):
        parser.error("--outstanding requires --house or --v4")
    if args.opportunity_bots and not args.adaptive:
        parser.error("--opportunity-bots requires --v4 --adaptive")
    if args.adaptive and not args.v4:
        parser.error("--adaptive requires --v4")
    if args.haggle and not (args.table or args.house or args.v4):
        parser.error("--haggle needs --table, --house or --v4")
    if args.table or args.balanced or args.house or args.v4:
        if any(
            (
                sum((args.table, args.balanced, args.house, args.v4)) > 1,
                args.turn_trading,
                args.combos,
                args.elegant,
                args.jobs,
                args.planner,
                args.secret,
                args.default_rent,
                args.household,
                args.negotiate,
                args.old_pricing,
                args.lease_trial,
                args.risk_spare,
                args.target is not None,
                args.wage is not None,
            )
        ):
            parser.error(
                "Choose one of --v4, --house, --table or --balanced, with optional seed and ledger or replay"
            )
        return
    if args.turn_trading and not args.combos:
        parser.error("--turn-trading requires --combos")
    if args.combos and args.elegant:
        parser.error("Select one experiment")
    if (args.elegant or args.combos) and any(
        (
            args.jobs,
            args.planner,
            args.secret,
            args.default_rent,
            args.household,
            args.negotiate,
        )
    ):
        parser.error("Choose --elegant or --combos on its own")
    if args.old_pricing and not args.jobs:
        parser.error("--old-pricing requires --jobs")
    if (args.lease_trial or args.risk_spare) and not (
        args.jobs or args.elegant or args.combos
    ):
        parser.error("Choose --jobs, --elegant or --combos")


def strategy_rules(args: argparse.Namespace) -> Rules:
    seats = {f"P{i}": name for i, name in enumerate(args.strategies, 1)}
    r = assign(flatmates() if args.v4 else house(), seats)
    if args.seller_mix:
        buyers = load_model(PRESETS.with_name("buyer-v3.json"))
        sellers = load_seller(PRESETS.with_name("seller-v1.json"))
        r = enable_buyers(upgrade_pricing(r), buyers, list(seats))
        r = enable_sellers(r, sellers, list(seats), pricing_only=True)
        return lineup(r, args.seller_mix)
    if args.buyer_pricing:
        r = upgrade_pricing(r)
    if args.ml_buyers:
        model = load_model(
            PRESETS.with_name((args.buyer_model or "buyer-v3") + ".json")
        )
        r = enable_buyers(r, model, args.ml_buyers)
    if args.ml_sellers:
        r = enable_sellers(
            r,
            load_seller(PRESETS.with_name("seller-v1.json")),
            args.ml_sellers,
            pricing_only=args.pricing_only,
        )
    return r


def select_rules(parser: argparse.ArgumentParser, args: argparse.Namespace) -> Rules:
    check_selection(parser, args)
    r = selected_game(parser, args)
    if args.outstanding:
        r = outstanding(r)
    if args.bluff_seats is None:
        if args.bluff_response or args.market_only:
            parser.error("Choose --bluff-seats to test reactions")
        return r
    if not args.seller_mix or not args.bluff_seats:
        parser.error("Use --bluff-seats with --seller-mix and --strategies")
    try:
        return bluff_policy(
            r,
            args.bluff_seats,
            args.bluff_response or "learn",
            rent=not args.market_only,
        )
    except ValueError as error:
        parser.error(str(error))


def selected_game(parser: argparse.ArgumentParser, args: argparse.Namespace) -> Rules:
    if args.strategies:
        return strategy_rules(args)
    if args.v4:
        r = upgrade(flatmates()) if args.adaptive else flatmates()
        seats = {
            f"P{i}": mode
            for i, mode in enumerate(args.opportunity_bots or [], 1)
            if mode != "planner"
        }
        return strategies(r, seats) if seats else r
    if args.house:
        return house()
    if args.table:
        return table(haggle=args.haggle)
    if args.balanced:
        return balanced()
    rules = load_rules(
        wage=args.wage,
        scenario=SCENARIO.with_name("powers.json")
        if args.planner
        else SCENARIO.with_name("secret.json")
        if args.secret
        else SCENARIO.with_name("default_rent.json")
        if args.default_rent
        else SCENARIO.with_name("household.json")
        if args.household
        else SCENARIO.with_name("phase3.json")
        if args.negotiate
        else SCENARIO,
    )
    if args.jobs or args.elegant or args.combos:
        rules = (
            combos(args.wage, open_trading=not args.turn_trading)
            if args.combos
            else elegant(args.wage)
            if args.elegant
            else jobs(args.wage, pricing=not args.old_pricing)
        )
        if args.lease_trial:
            rules = trial(rules, args.lease_trial)
        if args.risk_spare:
            rules.scenario["risk_spare"] = True
    elif args.planner:
        rules = planners(rules)
    if args.default_rent:
        rules.scenario["use_fallback"] = True
    if args.target is not None:
        if args.target < 1 or not (args.elegant or args.combos):
            parser.error("Use a positive --target with --elegant or --combos")
        rules.config["victory_target"] = args.target
    return rules


def main() -> None:
    parser = arguments()
    args = parser.parse_args()
    rules = select_rules(parser, args)
    if args.replay:
        history = replay(args.replay, rules, args.through)
        state = history.states[-1]
        print(len(history.events), "events verified", state.status, state.hash())
        if args.outstanding:
            print("outstanding", state.memory.get("outstanding", 0))
        for p, v in state.players.items():
            print(p, "cash", v.cash, "rent", v.rent, "banked", v.banked)
        return
    if args.through is not None:
        parser.error("--through needs --replay")
    run = simulate(args.seed, rules, ledger=args.ledger)
    print(
        rules.scenario["id"],
        len(run.negotiations),
        "negotiation events | excluded definitions",
        len(rules.excluded),
    )
    for month in range(1, run.final.month + 1):
        rows = [row for row in run.settlements if row["month"] == month]
        if args.outstanding:
            print(
                month,
                "due",
                rows[0]["household_due"],
                "paid",
                sum(row["paid"] for row in rows),
                "outstanding",
                rows[0]["household_short"],
            )
            continue
        print(
            month,
            "paid",
            sum(row["paid"] for row in rows),
            "strikes",
            rows[0]["strikes"],
        )
    if args.combos or args.balanced or args.table:
        print(
            run.final.status,
            run.final.month,
            "months",
            len(run.turns),
            "steps",
            run.final.hash(),
        )
    else:
        print(run.final.status, len(run.turns), "turns", run.final.hash())
    for player in results(rules, run):
        print(player)


if __name__ == "__main__":
    main()
