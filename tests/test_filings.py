import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET

from cashbridge.audit import _amount, verify
from cashbridge.filings import DOCUMENTS, extract
from cashbridge.snapshot import read

DATA = Path("data")


class SelectionTests(TestCase):
    def setUp(self):
        self.payload = json.loads((DATA / "MSFT.json").read_text())
        self.facts = self.payload["facts"]["us-gaap"]
        self.income = self.facts["NetIncomeLoss"]["units"]["USD"]
        self.latest = next(
            f for f in self.income if f["start"] == "2025-07-01" and f["end"] == "2026-06-30"
        )

    def test_year_end_uses_original_filing(self):
        group = extract("MSFT", self.payload)
        self.assertEqual([x.statement.end.year for x in group], list(range(2021, 2027)))
        self.assertEqual(group[1].statement.accession, "0001564590-22-026876")
        self.assertEqual(group[-1].statement.fcf, 66_987_000_000)

    def test_later_comparative_does_not_replace_original(self):
        self.income.append(dict(self.latest, fy=2027, val=1))
        actual = extract("MSFT", self.payload)[-1]
        self.assertEqual(actual.statement.income, 133_749_000_000)

    def test_filter_forms_units_and_quarters(self):
        other = dict(self.latest, val=-99)
        self.income.extend(
            [
                dict(other, form="10-K/A"),
                dict(other, form="10-Q"),
                dict(other, start="2026-04-01"),
            ]
        )
        self.facts["NetIncomeLoss"]["units"]["EUR"] = [other]
        self.assertEqual(extract("MSFT", self.payload)[-1].statement.income, self.latest["val"])

    def test_cutoff_uses_filing_date(self):
        def years(day):
            return len(extract("MSFT", self.payload, date(2026, 7, day)))

        self.assertEqual((years(28), years(29)), (5, 6))

    def test_missing_alias(self):
        del self.facts["PaymentsToAcquirePropertyPlantAndEquipment"]
        with self.assertRaisesRegex(ValueError, "missing purchases"):
            extract("MSFT", self.payload)

    def test_conflicting_aliases(self):
        self.facts["Revenues"] = {"units": {"USD": [self.latest]}}
        with self.assertRaisesRegex(ValueError, "conflicting revenue"):
            extract("MSFT", self.payload)

    def test_cannot_mix_accessions(self):
        self.latest["accn"] = "0000000000-26-000000"
        with self.assertRaisesRegex(ValueError, "missing"):
            extract("MSFT", self.payload)

    def test_wrong_issuer(self):
        with self.assertRaisesRegex(ValueError, "wrong CIK"):
            extract("META", self.payload)

    def test_duplicate_identical_facts(self):
        self.income.append(self.latest.copy())
        self.assertEqual(len(extract("MSFT", self.payload)), 6)

    def test_53_week_year_and_absent_fx(self):
        s = read(DATA)["AAPL"][2].statement
        self.assertEqual((s.end - s.start).days + 1, 371)
        self.assertIsNone(s.fx)
        self.assertEqual(s.residual, 0)

    def test_amazon_uses_gross_purchases(self):
        amazon = read(DATA)["AMZN"][-1]
        self.assertEqual(amazon.statement.purchases, 131_819_000_000)
        self.assertEqual(amazon.statement.fcf, 7_695_000_000)
        self.assertEqual(amazon.tags["purchases"], "PaymentsToAcquireProductiveAssets")

    def test_all_document_links_are_mapped(self):
        filings = [f for group in read(DATA).values() for f in group]
        self.assertEqual({f.statement.accession for f in filings}, set(DOCUMENTS))
        self.assertEqual(len(filings), 27)
        self.assertEqual(sum(len(f.tags) for f in filings), 210)


class InlineTests(TestCase):
    def test_scale_and_sign(self):
        node = ET.fromstring('<n scale="6" sign="-" format="ixt:num-dot-decimal">12,345</n>')
        self.assertEqual(_amount(node), -12_345_000_000)
        self.assertEqual(_amount(ET.fromstring('<n format="ixt:fixed-zero">—</n>')), 0)

    def test_wrong_period_and_wrong_unit_are_ineligible(self):
        filing = read(DATA)["MSFT"][-1]
        context = """<x:context id="year"><x:entity><x:identifier>789019</x:identifier></x:entity>
          <x:period><x:startDate>2025-07-01</x:startDate><x:endDate>2026-06-30</x:endDate>
          </x:period></x:context>"""
        facts = "".join(
            f'<i:nonFraction name="us-gaap:{tag}" unitRef="u" contextRef="year">'
            f"{getattr(filing.statement, field)}</i:nonFraction>"
            for field, tag in filing.tags.items()
        )
        xml = f"""<doc xmlns:x="http://www.xbrl.org/2003/instance"
           xmlns:i="http://www.xbrl.org/2013/inlineXBRL">{context}
           <x:unit id="u"><x:measure>iso4217:USD</x:measure></x:unit>{facts}</doc>"""
        with TemporaryDirectory() as temp:
            path = Path(temp) / "sample.htm"
            path.write_text(xml)
            self.assertEqual(verify(filing, path), 8)
            for bad in [
                xml.replace("2025-07-01", "2025-10-01"),
                xml.replace("USD", "EUR"),
                xml.replace("789019", "320193"),
                xml.replace("182935000000", "1"),
            ]:
                path.write_text(bad)
                with self.assertRaisesRegex(ValueError, "missing or different"):
                    verify(filing, path)
