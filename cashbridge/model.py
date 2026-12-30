"""Dollar amounts stay integral. Ratios and their products use exact fractions."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction


@dataclass(frozen=True)
class Statement:
    ticker: str
    start: date
    end: date
    filed: date
    accession: str
    revenue: int
    income: int
    operating: int
    purchases: int
    investing: int
    financing: int
    fx: int | None
    cash_change: int

    def __post_init__(self) -> None:
        if self.revenue <= 0:
            raise ValueError("revenue must be positive to calculate margins")
        if self.purchases < 0:
            raise ValueError("enter cash purchases as a positive outflow magnitude")
        if self.start >= self.end or self.filed < self.end:
            raise ValueError("inconsistent reporting dates")
        if self.residual:
            raise ValueError(
                f"{self.accession}: unexplained cash difference of {self.residual:,} USD"
            )

    @property
    def residual(self) -> int:
        """A missing separate FX line must still leave an exact tie."""
        return self.cash_change - (
            self.operating + self.investing + self.financing + (self.fx or 0)
        )

    @property
    def fcf(self) -> int:
        return self.operating - self.purchases

    @property
    def cash_margin(self) -> Fraction:
        return Fraction(self.operating, self.revenue)

    @property
    def intensity(self) -> Fraction:
        return Fraction(self.purchases, self.revenue)

    @property
    def margin(self) -> Fraction:
        return self.cash_margin - self.intensity


@dataclass(frozen=True)
class Bridge:
    sales: Fraction
    operations: Fraction
    investment: Fraction

    @property
    def change(self) -> Fraction:
        return self.sales + self.operations + self.investment


def decompose(before: Statement, after: Statement) -> Bridge:
    """Split the change in R × (operating cash margin − capex intensity).

    Averaging the two possible orders for changing revenue and the rates shares
    the interaction equally. No balancing item absorbs a rounding difference.
    """
    if before.ticker != after.ticker or before.end >= after.start:
        raise ValueError("select two non-overlapping years of one issuer, earlier first")

    average_sales = Fraction(before.revenue + after.revenue, 2)
    average_margin = (before.margin + after.margin) / 2
    return Bridge(
        sales=(after.revenue - before.revenue) * average_margin,
        operations=average_sales * (after.cash_margin - before.cash_margin),
        investment=-average_sales * (after.intensity - before.intensity),
    )
