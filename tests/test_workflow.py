import csv
import io
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from cashbridge.output import outputs
from cashbridge.snapshot import endpoint, read, refresh

DATA = Path("data")
CUTOFF = date.fromisoformat((DATA / "cutoff.txt").read_text().strip())


class BuildTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = outputs(read(DATA), CUTOFF)

    def test_rebuild_matches_checked_in_files(self):
        for name, text in self.files.items():
            self.assertEqual(text, (Path("docs") / name).read_text(encoding="utf-8"), name)

    def test_two_views_reconcile(self):
        for row in csv.DictReader(io.StringIO(self.files["bridges.csv"])):
            drivers = sum(
                float(row[k])
                for k in ("sales_effect", "cash_margin_effect", "intensity_effect")
            )
            expected = int(row["end_fcf"]) - int(row["start_fcf"])
            self.assertAlmostEqual(drivers, expected, delta=0.001)
            self.assertEqual(
                int(row["operating_change"]) + int(row["purchases_effect"]), expected
            )

    def test_annual_csv_units(self):
        rows = list(csv.DictReader(io.StringIO(self.files["annual.csv"])))
        self.assertEqual(len(rows), 27)
        for r in rows:
            self.assertEqual(int(r["fcf"]), int(r["operating"]) - int(r["purchases"]))
            self.assertAlmostEqual(float(r["margin"]), int(r["fcf"]) / int(r["revenue"]))
            self.assertEqual(int(r["residual"]), 0)

    def test_dashboard_has_no_remote_dependencies(self):
        html = self.files["index.html"]
        self.assertNotIn("{{payload}}", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("url(https", html)
        payload = json.loads(
            html.split('id="snapshot" type="application/json">')[1].split("</script>")[0]
        )
        self.assertEqual(len(payload["companies"]["MSFT"]["pairs"]), 15)


class RefreshTests(TestCase):
    def test_cannot_replace_original_snapshot(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            refresh(DATA, CUTOFF, "Test lab dev@example.org")

    def test_requires_contact_before_network_access(self):
        with TemporaryDirectory() as temp, patch("urllib.request.urlopen") as request:
            with self.assertRaisesRegex(ValueError, "SEC_USER_AGENT"):
                refresh(Path(temp) / "new", CUTOFF, "missing-contact")
            request.assert_not_called()

    @patch("time.sleep")
    @patch("urllib.request.urlopen")
    def test_fetch_with_recorded_responses(self, get, sleep):
        def respond(req, timeout):
            self.assertEqual(req.get_header("User-agent"), "Test lab dev@example.org")
            for ticker in read(DATA):
                if endpoint(ticker) == req.full_url:
                    return io.BytesIO((DATA / f"{ticker}.json").read_bytes())
            self.fail("unexpected SEC URL")

        get.side_effect = respond
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "new"
            refresh(folder, CUTOFF, "Test lab dev@example.org")
            self.assertEqual(read(DATA), read(folder))
            self.assertEqual(get.call_count, 5)
            self.assertEqual(sleep.call_count, 4)

    @patch("time.sleep")
    @patch("urllib.request.urlopen")
    def test_failed_download_leaves_no_partial_snapshot(self, get, sleep):
        get.side_effect = [io.BytesIO((DATA / "AAPL.json").read_bytes()), URLError("offline")]
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "new"
            with self.assertRaises(URLError):
                refresh(folder, CUTOFF, "Test lab dev@example.org")
            self.assertFalse(folder.exists())
