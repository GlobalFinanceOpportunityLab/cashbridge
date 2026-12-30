"""Keep small Company Facts extracts so the default path works offline."""

import json
import re
import time
import urllib.request
from datetime import date
from pathlib import Path

from .filings import ISSUERS, Filing, concepts, extract


def endpoint(ticker: str) -> str:
    return f"https://data.sec.gov/api/xbrl/companyfacts/CIK{ISSUERS[ticker][0]:010d}.json"


def project(ticker: str, raw: dict, cutoff: date) -> dict:
    """Drop unrelated concepts. Keep comparative periods to exercise the parser."""
    gaap = raw["facts"]["us-gaap"]
    selected = {}
    for tags in concepts(ticker).values():
        for tag in tags:
            rows = [
                fact
                for fact in gaap.get(tag, {}).get("units", {}).get("USD", [])
                if fact["form"] == "10-K"
                and (fact.get("fy") or 0) >= 2021
                and fact["filed"] <= cutoff.isoformat()
            ]
            if rows:
                selected[tag] = {"units": {"USD": rows}}
    return {"cik": raw["cik"], "facts": {"us-gaap": selected}}


def refresh(folder: Path, cutoff: date, agent: str) -> None:
    """Fetch into a new folder only after every issuer has passed validation."""
    if folder.exists():
        raise ValueError(f"choose a new snapshot directory, {folder} already exists")
    if not agent.isascii() or not agent.isprintable() or not re.search(r"\S+@\S+\.\S+", agent):
        raise ValueError("set SEC_USER_AGENT to a name and contact email")
    batch = {}
    for ticker in ISSUERS:
        if batch:
            time.sleep(0.5)
        request = urllib.request.Request(endpoint(ticker), headers={"User-Agent": agent})
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = project(ticker, json.load(response), cutoff)
        extract(ticker, payload, cutoff)
        batch[ticker] = payload
    save(folder, cutoff, batch)


def save(folder: Path, cutoff: date, batch: dict) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    for ticker, payload in batch.items():
        (folder / f"{ticker}.json").write_text(
            json.dumps(payload, indent=2) + "\n", encoding="utf-8"
        )
    (folder / "cutoff.txt").write_text(cutoff.isoformat() + "\n", encoding="ascii")


def read(folder: Path, cutoff: date | None = None) -> dict[str, list[Filing]]:
    through = date.fromisoformat((folder / "cutoff.txt").read_text(encoding="ascii").strip())
    if cutoff and cutoff > through:
        raise ValueError(f"snapshot only covers filings through {through}")
    panel = {}
    for ticker in ISSUERS:
        payload = json.loads((folder / f"{ticker}.json").read_text(encoding="utf-8"))
        panel[ticker] = extract(ticker, payload, cutoff or through)
    return panel
