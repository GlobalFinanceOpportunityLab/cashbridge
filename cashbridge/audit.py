"""A second read of the numbers, directly from a local inline-XBRL 10-K."""

from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from .filings import ISSUERS, Filing

XBRL = "{http://www.xbrl.org/2003/instance}"
IX = "{http://www.xbrl.org/2013/inlineXBRL}"


def _amount(node: ET.Element) -> Decimal:
    fmt = node.get("format", "").split(":")[-1]
    if fmt == "fixed-zero":
        return Decimal(0)
    if fmt not in ("num-dot-decimal", "numdotdecimal", ""):
        raise ValueError(f"unhandled number format {fmt}")
    digits = "".join(node.itertext()).strip().replace(",", "")
    amount = Decimal(digits).scaleb(int(node.get("scale", "0")))
    return -amount if node.get("sign") == "-" else amount


def verify(filing: Filing, path: Path) -> int:
    """Check consolidated annual USD facts. Only supports the formats in this sample."""
    root = ET.parse(path)
    s = filing.statement
    contexts = set()
    for context in root.iter(XBRL + "context"):
        if (
            context.find(".//" + XBRL + "segment") is not None
            or context.find(XBRL + "scenario") is not None
        ):
            continue
        if (
            context.findtext(".//" + XBRL + "startDate") == str(s.start)
            and context.findtext(".//" + XBRL + "endDate") == str(s.end)
            and int(context.findtext(".//" + XBRL + "identifier")) == ISSUERS[s.ticker][0]
        ):
            contexts.add(context.attrib["id"])

    dollars = {
        u.attrib["id"]
        for u in root.iter(XBRL + "unit")
        if u.findtext(XBRL + "measure", "").split(":")[-1] == "USD"
    }
    fields = {"us-gaap:" + tag: key for key, tag in filing.tags.items()}
    seen = defaultdict(set)
    for node in root.iter(IX + "nonFraction"):
        field = fields.get(node.get("name"))
        if field and node.get("contextRef") in contexts and node.get("unitRef") in dollars:
            seen[field].add(_amount(node))
    for field in fields.values():
        if seen[field] != {getattr(s, field)}:
            raise ValueError(
                f"{path.name}: {field} missing or different in the original filing"
            )
    return len(fields)
