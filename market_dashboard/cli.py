from __future__ import annotations

import argparse
import subprocess
import sys

from .pipeline import compute, compute_macro, refresh, refresh_macro


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="market-dashboard")
    subparsers = parser.add_subparsers(dest="command", required=True)

    refresh_parser = subparsers.add_parser("refresh", help="Fetch macro data by default, or portfolio data with --mode portfolio.")
    refresh_parser.add_argument("--mode", choices=["macro", "portfolio"], default="macro")
    refresh_parser.add_argument("--universe", choices=["all", "spy", "qqq"], default="all")
    refresh_parser.add_argument("--lookback-years", type=int, default=None)

    compute_parser = subparsers.add_parser("compute", help="Compute macro analytics by default, or portfolio analytics with --mode portfolio.")
    compute_parser.add_argument("--mode", choices=["macro", "portfolio"], default="macro")
    compute_parser.add_argument("--date", default="latest")

    macro_refresh_parser = subparsers.add_parser("macro-refresh", help="Fetch macro prices and rates.")
    macro_refresh_parser.add_argument("--lookback-years", type=int, default=10)

    macro_compute_parser = subparsers.add_parser("macro-compute", help="Compute macro dashboard analytics.")
    macro_compute_parser.add_argument("--date", default="latest")

    subparsers.add_parser("app", help="Launch the Streamlit dashboard.")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.command == "refresh":
        if args.mode == "portfolio":
            print(refresh(universe=args.universe, lookback_years=args.lookback_years or 3))
        else:
            print(refresh_macro(lookback_years=args.lookback_years or 10))
    elif args.command == "compute":
        if args.mode == "portfolio":
            print(compute(as_of=args.date))
        else:
            print(compute_macro(as_of=args.date))
    elif args.command == "macro-refresh":
        print(refresh_macro(lookback_years=args.lookback_years))
    elif args.command == "macro-compute":
        print(compute_macro(as_of=args.date))
    elif args.command == "app":
        subprocess.run([sys.executable, "-m", "streamlit", "run", "market_dashboard/app.py"], check=False)
