# Cash Bridge

**Why did Microsoft's free cash flow fall when operating cash flow rose by $46.8 billion?**

Between FY2025 and FY2026, Microsoft spent an additional $51.4 billion on property and equipment. That absorbed the increase in operating cash and another $4.6 billion. How much of the change in spending simply went along with higher sales?

Cash Bridge answers this question in two ways. It puts the original cash flows side by side, then separates the change in free cash flow into contributions from sales, operating cash margin and capital spending per dollar of revenue.

![Microsoft operating cash flow rose from $136.2bn to $182.9bn in FY2026. Free cash flow fell from $71.6bn to $67.0bn.](examples/microsoft.svg)

[Microsoft FY2026 filing, Item 8](https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm) · [Annual data](docs/annual.csv) · [All 60 comparisons](docs/bridges.csv)

## Try it

Download and extract the repository. Open `docs/index.html` in a browser for the interactive chart, the annual numbers and the source links. The page works offline except for links to the SEC. Choose **Cash flows** to see the direct reconciliation, or **Drivers** to separate scale from changes in rates.

For the Python version, open a terminal in the folder containing this README. Use Python 3.11 or newer. All runtime and test dependencies are in the standard library. On Windows, `py` also works in place of `python`.

```sh
python -m cashbridge compare MSFT 2025 2026
python -m cashbridge compare AMZN 2022 2023
python -m unittest discover -s tests -v
```

The first comparison gives the following contributions in USD millions.

| Component | Amount |
| --- | ---: |
| FY2025 free cash flow | 71,611.00 |
| Sales | +11,427.58 |
| Operating cash margin | +20,848.68 |
| Capex intensity | −36,900.26 |
| **Net change** | **−4,624.00** |
| **FY2026 free cash flow** | **66,987.00** |

The $36.9 billion contribution measures the effect of spending **more per dollar of sales**, evaluated at average sales. The $51.4 billion increase is the **total** change in cash purchases. The two numbers answer different questions. Neither tells us what the new assets will earn.

## The calculation

Define free cash flow here as cash from operations less gross cash purchases of property and equipment. Write revenue as R, operating cash divided by revenue as m, and purchases divided by revenue as k. Then FCF = R × (m − k).

| Effect | Calculation |
|---|---|
| Sales | Change in revenue × average FCF margin |
| Operating cash margin | Average revenue × change in m |
| Capex intensity | −Average revenue × change in k |

Each average uses the two endpoints. Changing revenue first and margins second gives a different split from doing it in the opposite order. The midpoint formula averages the two orders. The three terms add to the observed change exactly, even across a loss year. These are accounting contributions. They cannot establish a causal relationship.

The Python code keeps source amounts in integer dollars and uses `fractions.Fraction` before converting to display values. The browser draws from Python's precomputed results. Reported margins in the CSV are decimal ratios, so 0.20 means 20%. The driver and cash flow columns in the comparisons file are two alternative decompositions. Do not add all five columns together.

## A second example in Python

How often did operating cash rise while free cash flow fell? Run this from the repository root.

```python
from itertools import pairwise
from pathlib import Path

from cashbridge.snapshot import read

for ticker, filings in read(Path("data")).items():
    for prior, current in pairwise(filings):
        a, b = prior.statement, current.statement
        if b.operating > a.operating and b.fcf < a.fcf:
            print(ticker, b.end.year, f"{(b.fcf - a.fcf) / 1e9:+.2f}bn")
```

## Coverage and checks

The snapshot includes 27 original 10-Ks filed through 30 December 2026. The series begins in FY2021. Apple and Microsoft end in FY2026, and Alphabet, Amazon and Meta end in FY2025. The sample is a fixed group of five issuers. A fiscal year label can represent different months for different companies.

- [Filing selection](cashbridge/filings.py) groups facts by accession, filing date and exact period. It rejects conflicting aliases and incomplete rows. Apple FY2023 is a 53-week year.
- [Cash check](cashbridge/model.py) reconciles operating, investing and financing flows plus the exchange-rate effect to the reported change in cash. Apple has no separately tagged FX line in this sample. The field stays blank and the other three flows must still reconcile.
- [Inline check](cashbridge/audit.py) reads a local copy of an original SEC inline XBRL document. It matches issuer, period, currency and consolidated context, then applies the sign and scale on the page. The 210 selected values in the snapshot were cross-checked this way. Both sources reflect the same issuer filings.
- [Tests](tests) include negative cash flows, dates, duplicate facts, mismatched units, failed refreshes, alternative orders of attribution and 1,000 seeded synthetic cases.

For a direct check, download the [original FY2026 Microsoft document](https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm) as the original XHTML source, preserving its tags. Use the actual path in the following command. A browser's transformed reading view may strip the tags.

```sh
python -m cashbridge audit MSFT 2026 msft-20260630.htm
```

The expected result is eight matching facts. Full SEC documents are excluded from this repository.

## Rebuild or update

```sh
python -m cashbridge build
python examples/microsoft.py
```

The first command regenerates the self-contained page and two CSV files in `docs/`. The second redraws the historical example in this README. The GitHub workflow runs offline tests and checks the generated files for changes.

For an optional online refresh, set `SEC_USER_AGENT` in your environment to your name or organization and a real contact email. Follow the [SEC access guidelines](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). No API key is needed. The client requests one Company Facts document per issuer, sequentially, with a pause between requests.

```sh
python -m cashbridge refresh --out snapshots/new
python -m cashbridge --data snapshots/new build --out build/review
```

Use an unused folder for each refresh. The sample stays intact. Review changed tags, new fiscal years and purchase definitions against the filings before accepting a refresh. The optional `--through YYYY-MM-DD` on refresh sets a filing-date cutoff. It cannot reconstruct historical API revisions.

## Interpretation

Free cash flow has several definitions. For example, [Amazon's FY2025 reconciliation](https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm) nets proceeds and incentives against purchases. Its figure is $11.194 billion. Using gross purchases gives $7.695 billion. That $3.499 billion difference comes from a measurement choice.

This calculation does not deduct acquisitions, principal repayments or other mandatory uses of cash. It does not measure cash available for distribution. Comparisons omit later restatements and make no adjustment for inflation, differing period lengths or financing arrangements. This project is for financial education.

[Data notes and source links](data/README.md) · [SEC guidance on non-GAAP measures, question 102.07](https://www.sec.gov/rules-regulations/staff-guidance/corporation-finance-interpretations/non-gaap-financial-measures)

DM Sans and Fraunces retain their [font licenses](cashbridge/templates/fonts). The generated page embeds those notices and requires no external fonts.

## Development

The module commands above work from an extracted checkout. For an optional command-line installation, use `python -m pip install .` from the repository root. The wheel contains the code and browser templates. Keep the data directory alongside your checkout. When running elsewhere, supply its path before the command, for example `cashbridge --data /path/to/data compare MSFT 2025 2026`.

To change the web interface, edit [the source templates](cashbridge/templates) and run the build before testing. The generated page is self-contained and can be served as a static file. To experiment with another company, inspect the issuer's annual statement, add its CIK, review its fiscal-year convention and confirm each tag before extending the sample and its checks.
