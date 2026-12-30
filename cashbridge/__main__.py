"""Run from the repository root with python -m cashbridge."""

import argparse
import os
from datetime import date
from decimal import InvalidOperation
from pathlib import Path
from xml.etree.ElementTree import ParseError

from .audit import verify
from .filings import ISSUERS
from .model import decompose
from .output import outputs
from .snapshot import read, refresh


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Explain a change in free cash flow from 10-K filings."
    )
    cli.add_argument("--data", type=Path, default=Path("data"), help="snapshot directory")
    commands = cli.add_subparsers(required=True, dest="command")
    pair = commands.add_parser("compare", help="compare any two available fiscal years")
    pair.add_argument("ticker", type=str.upper, choices=ISSUERS)
    pair.add_argument("earlier", type=int)
    pair.add_argument("later", type=int)
    build = commands.add_parser("build", help="generate the website and two CSV tables")
    build.add_argument("--out", type=Path, default=Path("docs"))
    check = commands.add_parser(
        "audit", help="check a saved SEC inline 10-K against the extract"
    )
    check.add_argument("ticker", type=str.upper, choices=ISSUERS)
    check.add_argument("year", type=int)
    check.add_argument("document", type=Path)
    fetch = commands.add_parser("refresh", help="download Company Facts into a new directory")
    fetch.add_argument("--out", type=Path, required=True)
    fetch.add_argument("--through", type=date.fromisoformat, default=date.today())
    return cli


def main() -> None:
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command == "refresh":
            if args.through > date.today():
                raise ValueError("the filing cutoff must not be in the future")
            refresh(args.out, args.through, os.environ.get("SEC_USER_AGENT", ""))
            print(f"Saved to {args.out}")
            return
        panel = read(args.data)
        if args.command == "build":
            cutoff = date.fromisoformat((args.data / "cutoff.txt").read_text().strip())
            files = outputs(panel, cutoff)
            args.out.mkdir(parents=True, exist_ok=True)
            for filename, text in files.items():
                (args.out / filename).write_text(text, encoding="utf-8", newline="\n")
            print(f"Built {args.out / 'index.html'} and CSV tables")
            return

        records = {f.statement.end.year: f for f in panel[args.ticker]}

        def select(year):
            if year not in records:
                raise ValueError(
                    f"no {args.ticker} FY{year} filing. Available years: {', '.join(map(str, records))}"
                )
            return records[year]

        if args.command == "audit":
            count = verify(select(args.year), args.document)
            print(f"{args.ticker} FY{args.year} | {count} matching facts")
            return
        first, last = select(args.earlier), select(args.later)
        a, b = first.statement, last.statement
        bridge = decompose(a, b)
        print(f"{a.ticker}  FY{a.end.year} to FY{b.end.year}  |  USD millions")
        for label, amount in [
            ("Opening free cash flow", a.fcf),
            ("Sales", bridge.sales),
            ("Operating cash margin", bridge.operations),
            ("Capex intensity", bridge.investment),
            ("Net change", bridge.change),
            ("Closing free cash flow", b.fcf),
        ]:
            print(f"{label:<25}{float(amount) / 1e6:>14,.2f}")
        print(first.url, last.url, sep="\n")
    except (ValueError, OSError, ParseError, InvalidOperation, KeyError, TypeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
