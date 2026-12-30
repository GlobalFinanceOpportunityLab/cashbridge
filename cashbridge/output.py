"""Generate the offline explorer and flat files from the same validated statements."""

import base64
import csv
import json
from datetime import date
from io import StringIO
from itertools import combinations
from pathlib import Path

from .filings import ISSUERS, Filing
from .model import Statement, decompose


def annual(filing: Filing) -> dict:
    s = filing.statement
    return {
        "ticker": s.ticker,
        "fy": s.end.year,
        "start": s.start.isoformat(),
        "end": s.end.isoformat(),
        "filed": s.filed.isoformat(),
        "revenue": s.revenue,
        "income": s.income,
        "operating": s.operating,
        "purchases": s.purchases,
        "fcf": s.fcf,
        "cash_margin": float(s.cash_margin),
        "intensity": float(s.intensity),
        "margin": float(s.margin),
        "investing": s.investing,
        "financing": s.financing,
        "fx": s.fx,
        "cash_change": s.cash_change,
        "residual": s.residual,
        "accession": s.accession,
        "url": filing.url,
    }


def comparison(a: Statement, b: Statement) -> dict:
    parts = decompose(a, b)
    change = b.fcf - a.fcf
    if parts.change != change:
        raise ArithmeticError("bridge does not reconcile")

    return {
        "ticker": a.ticker,
        "from_fy": a.end.year,
        "to_fy": b.end.year,
        "start_fcf": a.fcf,
        "sales_effect": float(parts.sales),
        "cash_margin_effect": float(parts.operations),
        "intensity_effect": float(parts.investment),
        "operating_change": b.operating - a.operating,
        "purchases_effect": a.purchases - b.purchases,
        "net_change": change,
        "end_fcf": b.fcf,
    }


def csv_text(rows: list[dict]) -> str:
    buf = StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def outputs(panel: dict[str, list[Filing]], cutoff: date) -> dict[str, str]:
    companies = {}
    annual_rows, bridge_rows = [], []
    for ticker, filings in panel.items():
        if len(filings) < 2:
            raise ValueError(f"{ticker}: at least two filings are needed")
        records = [annual(f) for f in filings]
        pairs = [comparison(a.statement, b.statement) for a, b in combinations(filings, 2)]
        companies[ticker] = {
            "name": ISSUERS[ticker][1],
            "years": {
                s["fy"]: {**s, "tags": f.tags} for s, f in zip(records, filings, strict=True)
            },
            "pairs": {f"{p['from_fy']}-{p['to_fy']}": p for p in pairs},
            "csv": csv_text(records),
        }
        annual_rows.extend(records)
        bridge_rows.extend(pairs)

    # Inline all assets for file:// use and static hosting, including the export.
    templates = Path(__file__).with_name("templates")
    page = (templates / "index.html").read_text(encoding="utf-8")
    for name in ("styles.css", "explorer.js"):
        page = page.replace("{{" + name + "}}", (templates / name).read_text(encoding="utf-8"))
    for asset in sorted((templates / "fonts").iterdir()):
        if asset.suffix == ".woff":
            text = base64.b64encode(asset.read_bytes()).decode("ascii")
        else:
            text = asset.read_text(encoding="utf-8")
        page = page.replace("{{" + asset.name + "}}", text)
    payload = json.dumps(
        {"through": cutoff.isoformat(), "companies": companies},
        separators=(",", ":"),
        allow_nan=False,
    ).replace("<", r"\u003c")
    return {
        "index.html": page.replace("{{payload}}", payload),
        "annual.csv": csv_text(annual_rows),
        "bridges.csv": csv_text(bridge_rows),
    }
