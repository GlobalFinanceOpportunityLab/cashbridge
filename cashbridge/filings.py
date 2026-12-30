"""Narrow, explicit mappings for five companies with a fiscal year ending in the label year."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .model import Statement

ISSUERS = {
    "AAPL": (320193, "Apple"),
    "GOOGL": (1652044, "Alphabet"),
    "AMZN": (1018724, "Amazon"),
    "META": (1326801, "Meta Platforms"),
    "MSFT": (789019, "Microsoft"),
}

DOCUMENTS = json.loads(Path(__file__).with_name("documents.json").read_text(encoding="utf-8"))

TAGS = {
    "revenue": ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"),
    "income": ("NetIncomeLoss",),
    "operating": ("NetCashProvidedByUsedInOperatingActivities",),
    "investing": ("NetCashProvidedByUsedInInvestingActivities",),
    "financing": ("NetCashProvidedByUsedInFinancingActivities",),
    "cash_change": (
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriod"
        "IncreaseDecreaseIncludingExchangeRateEffect",
    ),
    "fx": (
        "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
        "IncludingDisposalGroupAndDiscontinuedOperations",
        "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "EffectOfExchangeRateOnCashAndCashEquivalents",
    ),
}


def concepts(ticker: str) -> dict[str, tuple[str, ...]]:
    # Amazon uses this broader tag for the purchases line in its cash flow statement.
    tag = (
        "PaymentsToAcquireProductiveAssets"
        if ticker == "AMZN"
        else "PaymentsToAcquirePropertyPlantAndEquipment"
    )
    return {**TAGS, "purchases": (tag,)}


@dataclass(frozen=True)
class Filing:
    statement: Statement
    tags: dict[str, str]

    @property
    def url(self) -> str:
        s = self.statement
        cik = ISSUERS[s.ticker][0]
        folder = s.accession.replace("-", "")
        document = DOCUMENTS.get(s.accession, f"{s.accession}-index.html")
        return f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{document}"


def _period(fact: dict, cutoff: date) -> tuple[date, date, date, str] | None:
    if fact["form"] != "10-K" or fact.get("fp") != "FY":
        return None
    filed = date.fromisoformat(fact["filed"])
    if filed > cutoff:
        return None
    start = date.fromisoformat(fact["start"])
    end = date.fromisoformat(fact["end"])
    # A later 10-K repeats earlier years under the later filing's FY label.
    if fact["fy"] != end.year or (end - start).days + 1 not in (364, 365, 366, 371):
        return None
    if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", fact["accn"]):
        raise ValueError("invalid accession number")
    return start, end, filed, fact["accn"]


def extract(ticker: str, payload: dict, cutoff: date = date.max) -> list[Filing]:
    """Select one consistent annual context per original 10-K, or fail closed."""
    if int(payload["cik"]) != ISSUERS[ticker][0]:
        raise ValueError(f"{ticker}: wrong CIK")
    gaap = payload["facts"]["us-gaap"]
    groups = defaultdict(dict)
    mapping = concepts(ticker)
    for field, aliases in mapping.items():
        for tag in aliases:
            for fact in gaap.get(tag, {}).get("units", {}).get("USD", []):
                key = _period(fact, cutoff)
                if key is None:
                    continue
                value = fact["val"]
                if type(value) is not int:
                    raise ValueError(f"{tag}: expected whole USD")
                row = groups[key]
                if field in row and row[field][0] != value:
                    raise ValueError(f"{key[-1]}: conflicting {field} facts")
                row.setdefault(field, (value, tag))

    filings = []
    for (start, end, filed, accn), row in sorted(groups.items()):
        values = {field: pair[0] for field, pair in row.items()}
        if ticker == "AAPL":
            values.setdefault("fx", None)
        missing = sorted(mapping.keys() - values.keys())
        if missing:
            raise ValueError(f"{accn}: missing {', '.join(missing)}")
        if filings and (
            start != filings[-1].statement.end + timedelta(days=1)
            or end.year != filings[-1].statement.end.year + 1
        ):
            raise ValueError(f"{ticker}: gap or overlap before {end}")
        statement = Statement(ticker, start, end, filed, accn, **values)
        filings.append(Filing(statement, {field: pair[1] for field, pair in row.items()}))
    if not filings:
        raise ValueError(f"{ticker}: no eligible annual filings by {cutoff}")
    return filings
