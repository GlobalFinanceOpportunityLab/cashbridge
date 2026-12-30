"""Draw the README figure from the annual export, with no charting dependency."""

import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INK, GREEN, ORANGE = "#0b392e", "#00694c", "#ffb17d"


def label(x, y, text, size=16, color=INK, align="middle"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
        f'fill="{color}">{escape(text)}</text>'
    )


def make_chart() -> str:
    with (ROOT / "docs/annual.csv").open(encoding="utf-8") as stream:
        rows = [
            r
            for r in csv.DictReader(stream)
            if r["ticker"] == "MSFT" and 2021 <= int(r["fy"]) <= 2026
        ]

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 412" '
        'font-family="Arial, sans-serif" role="img" aria-labelledby="title">',
        '<title id="title">Microsoft operating cash flow split between capital spending and free cash flow, 2021 to 2026</title>',
        '<rect width="940" height="412" rx="12" fill="#f9f8ef"/>',
        label(38, 43, "Microsoft  /  Where operating cash went", 24, align="start"),
        label(38, 72, "USD billions  ·  Fiscal years ended 30 June", 15, align="start"),
    ]
    for x, colour, name in ((578, GREEN, "Free cash flow"), (752, ORANGE, "Cash capex")):
        svg.append(f'<rect x="{x}" y="34" width="14" height="14" fill="{colour}"/>')
        svg.append(label(x + 21, 47, name, 16, align="start"))

    for i, row in enumerate(rows):
        x = 110 + 144 * i
        bottom = 325
        for field, fill, ink in (("fcf", GREEN, "white"), ("purchases", ORANGE, INK)):
            amount = int(row[field]) / 1e9
            height = amount * 1.16
            bottom -= height
            svg.append(
                f'<rect x="{x - 52}" y="{bottom:.3f}" width="104" height="{height:.3f}" fill="{fill}"/>'
            )
            svg.append(label(x, bottom + height / 2 + 5, f"{amount:.1f}", 15, ink))
        svg.append(label(x, bottom - 10, f"{int(row['operating']) / 1e9:.1f}"))
        svg.append(label(x, 350, row["fy"]))
    svg.append(
        label(
            38,
            391,
            "Source    Microsoft Forms 10-K    /    GFO Lab calculations    /    Totals use unrounded amounts.",
            14,
            align="start",
        )
    )
    return "\n".join([*svg, "</svg>", ""])


if __name__ == "__main__":
    (ROOT / "examples/microsoft.svg").write_text(make_chart(), encoding="utf-8", newline="\n")
