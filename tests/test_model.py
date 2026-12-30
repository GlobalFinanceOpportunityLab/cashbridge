from dataclasses import replace
from datetime import date
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from random import Random
from unittest import TestCase

from cashbridge import Bridge, Statement, decompose
from cashbridge.snapshot import read


def sample(year, revenue, operating, purchases):
    return Statement(
        ticker="TEST",
        start=date(year, 1, 1),
        end=date(year, 12, 31),
        filed=date(year + 1, 2, 10),
        accession="test",
        revenue=revenue,
        income=8,
        operating=operating,
        purchases=purchases,
        investing=-purchases,
        financing=0,
        fx=0,
        cash_change=operating - purchases,
    )


class DecompositionTests(TestCase):
    def setUp(self):
        self.a = sample(2024, 100, 30, 10)
        self.b = sample(2025, 200, 80, 40)

    def test_growth_can_mask_offsetting_rate_changes(self):
        self.assertEqual(decompose(self.a, self.b), Bridge(20, 15, -15))

    def test_more_spending_can_mean_lower_intensity(self):
        b = sample(2025, 300, 90, 15)
        self.assertGreater(b.purchases, self.a.purchases)
        self.assertEqual(decompose(self.a, b).investment, 10)

    def test_flat_revenue(self):
        self.assertEqual(decompose(self.a, sample(2025, 100, 10, 35)), Bridge(0, -20, -25))

    def test_constant_margins(self):
        self.assertEqual(decompose(self.a, sample(2025, 300, 90, 30)), Bridge(40, 0, 0))

    def test_loss_to_profit_without_dividing_by_fcf(self):
        for fcf in (-5, 0, 1):
            a = sample(2024, 100, fcf + 5, 5)
            self.assertEqual(decompose(a, self.b).change, 40 - fcf)

    def test_nonpositive_revenue(self):
        with self.assertRaisesRegex(ValueError, "revenue"):
            sample(2024, 0, 10, 0)

    def test_negative_outflow(self):
        with self.assertRaisesRegex(ValueError, "outflow"):
            sample(2024, 100, 10, -10)

    def test_unmatched_cash_movement(self):
        with self.assertRaisesRegex(ValueError, "unexplained"):
            replace(self.a, financing=-1)

    def test_wrong_pair(self):
        for x, y in [
            (self.b, self.a),
            (self.a, self.a),
            (self.a, replace(self.b, ticker="OTHER")),
        ]:
            with self.assertRaisesRegex(ValueError, "earlier first"):
                decompose(x, y)

    def test_exact_reconciliation_on_random_statements(self):
        rng = Random(5)
        for _ in range(1000):
            a, b = (
                sample(
                    year,
                    rng.randint(1, 10**12),
                    rng.randint(-(10**10), 10**10),
                    rng.randint(0, 10**10),
                )
                for year in (2022, 2025)
            )
            bridge = decompose(a, b)
            self.assertIsInstance(bridge.change, Fraction)
            self.assertEqual(bridge.change, b.fcf - a.fcf)

    def test_all_pairs_against_both_repricing_orders(self):
        panel = read(Path("data"))
        count = 0
        for records in panel.values():
            for first, last in combinations(records, 2):
                a, b = first.statement, last.statement
                parts = decompose(a, b)
                # Reprice the old margin on new sales, then reverse the order.
                growth_first = b.revenue * a.margin - a.fcf
                growth_last = b.fcf - a.revenue * b.margin
                self.assertEqual(parts.sales, (growth_first + growth_last) / 2)
                old_rate_effect = b.purchases - a.intensity * b.revenue
                new_rate_effect = b.intensity * a.revenue - a.purchases
                self.assertEqual(parts.investment, -(old_rate_effect + new_rate_effect) / 2)
                self.assertEqual(parts.change, b.fcf - a.fcf)
                count += 1
        self.assertEqual(count, 60)
