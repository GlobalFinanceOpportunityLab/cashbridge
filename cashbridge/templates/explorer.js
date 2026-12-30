"use strict";

const byId = (id) => document.getElementById(id);
const { companies, through } = JSON.parse(byId("snapshot").textContent);
const company = byId("company"),
  start = byId("start"),
  end = byId("end");
const millions = (n) =>
  n == null ? "—" : (n / 1e6).toLocaleString("en-US", { maximumFractionDigits: 3 });
const format = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const usd = (n) => (n < 0 ? "−" : "") + "$" + format.format(Math.abs(n) / 1e9);
const pct = (n) => (100 * n).toFixed(1) + "%";
const when = (iso) =>
  new Date(iso + "T00:00Z").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
let mode = "drivers";

function choices(menu, items, selected) {
  menu.replaceChildren(...items.map(([key, label]) => new Option(label, key)));
  menu.value = selected;
}

function loadCompany() {
  const years = Object.keys(companies[company.value].years);
  choices(
    start,
    years.slice(0, -1).map((y) => [y, "FY" + y]),
    years.at(-2),
  );
  choices(
    end,
    years.slice(1).map((y) => [y, "FY" + y]),
    years.at(-1),
  );
  render();
}

function selected() {
  const c = companies[company.value];
  return {
    c,
    a: c.years[start.value],
    b: c.years[end.value],
    pair: c.pairs[start.value + "-" + end.value],
  };
}

// Python calculates the contributions. The running sum only positions the bars.
function draw() {
  const { pair: p } = selected();
  const container = byId("plot");
  const w = Math.max(265, container.clientWidth);
  const small = w < 480;
  const h = small ? 249 : 286;
  const pad = small ? 4 : 39;
  const bars =
    mode === "drivers"
      ? [
          ["Sales", p.sales_effect],
          ["Cash margin", p.cash_margin_effect],
          ["Capex intensity", p.intensity_effect],
        ]
      : [
          ["Operating cash", p.operating_change],
          ["Capex effect", p.purchases_effect],
        ];
  let running = p.start_fcf;
  const series = [["FY" + p.from_fy, 0, running]];
  for (const [name, amount] of bars) {
    series.push([name, running, running + amount]);
    running += amount;
  }
  series.push(["FY" + p.to_fy, 0, p.end_fcf]);
  const values = series.flatMap(([, x, y]) => [x / 1e9, y / 1e9]);
  const min = Math.min(...values),
    max = Math.max(...values);
  const step =
    [1, 2, 5, 10, 20, 25, 40, 50, 100, 200, 500, 1000].find((n) => n * 5 >= max - min) ||
    Math.ceil((max - min) / 5);
  const lo = Math.floor(min / step) * step,
    hi = Math.ceil(max / step) * step || (lo === 0 ? 1 : 0);
  const y = (value) => 24 + ((hi - value) / (hi - lo)) * (h - 92);
  const slot = (w - pad - 4) / series.length,
    bar = slot * (small ? 0.6 : 0.56);
  const font = small ? Math.min(13, slot / 4.65) : 14;
  const desc = series.map(([name, x, z]) => name + " " + usd(z - x) + " billion").join(", ");
  const svg = [
    '<svg role="img" aria-label="' +
      desc +
      '" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" text-anchor="middle" fill="#153d32">',
  ];
  for (let tick = lo; tick <= hi; tick += step) {
    const yy = y(tick);
    svg.push(
      '<path d="M' +
        pad +
        " " +
        yy +
        " H" +
        (w - 3) +
        '" stroke="' +
        (tick === 0 ? "#849b92" : "#e4e9e5") +
        '"/>',
    );
    if (!small)
      svg.push(
        '<text text-anchor="end" font-size="12" x="27" y="' +
          (yy + 4) +
          '" fill="#51665c">' +
          tick +
          "</text>",
      );
  }
  series.forEach(([name, x, z], i) => {
    const total = i === 0 || i === series.length - 1;
    const mid = pad + slot * (i + 0.5);
    const top = y(Math.max(x, z) / 1e9),
      low = y(Math.min(x, z) / 1e9);
    const amount = z - x;
    const colour = total ? "#103e32" : amount >= 0 ? "#008361" : "#bf5028";
    const label =
      (!total && amount > 0 ? "+" : amount < 0 ? "−" : "") + format.format(Math.abs(amount) / 1e9);
    if (i > 0) {
      const height = y((total ? z : x) / 1e9);
      svg.push(
        '<path d="M' +
          (mid - slot + bar / 2) +
          " " +
          height +
          " H" +
          (mid - bar / 2) +
          '" stroke="#728b80" stroke-dasharray="4 3"/>',
      );
    }
    const textY = amount >= 0 ? top - 8 : low + font + 5;
    svg.push(
      '<rect x="' +
        (mid - bar / 2) +
        '" y="' +
        top +
        '" width="' +
        bar +
        '" height="' +
        (low - top) +
        '" fill="' +
        colour +
        '" rx="2"/>',
    );
    svg.push(
      '<text x="' +
        mid +
        '" y="' +
        textY +
        '" font-size="' +
        font +
        '" font-weight="700" fill="' +
        (amount < 0 && !total ? "#a8401c" : "#103d32") +
        '">' +
        label +
        "</text>",
    );
    const lines = small || slot < 126 ? name.split(" ") : [name];
    lines.forEach((txt, j) =>
      svg.push(
        '<text x="' +
          mid +
          '" y="' +
          (h - 28 + 18 * j) +
          '" font-size="' +
          (small ? Math.min(12, slot / 4.75) : 13) +
          '">' +
          txt +
          "</text>",
      ),
    );
  });
  container.innerHTML = svg.join("") + "</svg>";
}

function movement(value) {
  if (!value) return "was unchanged";
  return (value > 0 ? "rose " : "fell ") + usd(Math.abs(value)) + "bn";
}

function render() {
  const { c, a, b, pair: p } = selected();
  byId("label").textContent = c.name + " · FY" + b.fy + " FCF";
  byId("total").innerHTML = usd(b.fcf) + "<span>bn</span>";
  byId("delta").textContent = (p.net_change > 0 ? "+" : "") + usd(p.net_change) + "bn vs FY" + a.fy;
  byId("delta").className = p.net_change < 0 ? "down" : "";
  const largest = [
    ["sales", p.sales_effect],
    ["operating cash margin", p.cash_margin_effect],
    ["capex intensity", p.intensity_effect],
  ].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
  byId("narrative").textContent =
    "Operating cash flow " +
    movement(p.operating_change) +
    ". Cash purchases of property and equipment " +
    movement(-p.purchases_effect) +
    ".";
  byId("metrics").innerHTML = [
    ["Operating cash margin", "cash_margin"],
    ["Capex intensity", "intensity"],
    ["FCF margin", "margin"],
  ]
    .map(
      ([name, key]) => "<p>" + name + "<strong>" + pct(a[key]) + " → " + pct(b[key]) + "</strong></p>",
    )
    .join("");
  const [driver, impact] = largest;
  const outcome = (impact < 0 ? "reduced" : "increased") + " FCF by " + usd(Math.abs(impact)) + "bn.";
  const drivers = {
    sales:
      "Revenue moved from " +
      usd(a.revenue) +
      "bn to " +
      usd(b.revenue) +
      "bn. At the average FCF margin, that " +
      outcome,
    "capex intensity":
      "Capital spending went from " +
      pct(a.intensity) +
      " to " +
      pct(b.intensity) +
      " of revenue. At average revenue, that change " +
      outcome,
    "operating cash margin":
      "Operating cash flow went from " +
      pct(a.cash_margin) +
      " to " +
      pct(b.cash_margin) +
      " of revenue. At average revenue, that change " +
      outcome,
  };
  byId("explain").textContent =
    mode === "drivers"
      ? drivers[driver]
      : "Each extra dollar of operating cash increases free cash flow by a dollar. Each extra dollar of purchases reduces it by a dollar.";
  const rows = Object.values(c.years);
  byId("history-title").textContent = c.name + " · Annual figures";
  byId("history").innerHTML = rows
    .map(
      (r) =>
        '<tr class="' +
        (r === a || r === b ? "picked" : "") +
        '"><td>' +
        when(r.end) +
        "</td>" +
        [r.revenue, r.income, r.operating, r.purchases]
          .map((m) => "<td>" + millions(m) + "</td>")
          .join("") +
        "<td><strong>" +
        millions(r.fcf) +
        "</strong></td><td>" +
        pct(r.margin) +
        '</td><td><a target="_blank" rel="noopener" aria-label="Open ' +
        r.ticker +
        " FY" +
        r.fy +
        ' 10-K" href="' +
        r.url +
        '">10-K ↗</a></td></tr>',
    )
    .join("");
  byId("basis").textContent =
    "FCF = operating cash flow less gross cash purchases of property and equipment. " +
    (company.value === "AMZN" && c.years[2025]
      ? "Amazon deducts purchases net of sale proceeds and incentives in its own FY2025 measure. The gross convention here gives $" +
        millions(c.years[2025].fcf) +
        "m versus Amazon’s $11,194m for that year."
      : "FCF margin divides that result by revenue. The figures may differ from company-defined measures.");
  byId("download").title = "Export all " + c.name + " fiscal years in USD";
  byId("trace-head").innerHTML =
    "<tr><th>USD millions</th><th>FY" + a.fy + "</th><th>FY" + b.fy + "</th></tr>";
  const fields = [
    ["Operations", "operating"],
    ["Investing", "investing"],
    ["Financing", "financing"],
    ["Exchange rate effect", "fx"],
    ["Reported change in cash", "cash_change"],
    ["Unexplained difference", "residual"],
  ];
  byId("trace").innerHTML = fields
    .map(
      ([label, k]) =>
        "<tr><td>" + label + "</td><td>" + millions(a[k]) + "</td><td>" + millions(b[k]) + "</td></tr>",
    )
    .join("");
  byId("sources").innerHTML = [a, b]
    .map(
      (r) =>
        '<p><a target="_blank" rel="noopener" href="' +
        r.url +
        '">FY' +
        r.fy +
        " · " +
        r.accession +
        " ↗</a><br>" +
        when(r.start) +
        " – " +
        when(r.end) +
        "<br>Filed " +
        when(r.filed) +
        (r.fx == null ? " · No separate FX line" : "") +
        "</p>",
    )
    .join("");
  byId("tags").innerHTML = [a, b]
    .map(
      (r) =>
        "<div><h3>FY" +
        r.fy +
        "</h3>" +
        Object.entries(r.tags)
          .map(([k, v]) => k.replace("_", " ") + "<code>" + v + "</code>")
          .join("") +
        "</div>",
    )
    .join("");
  draw();
}

byId("cutoff").textContent = when(through);
choices(
  company,
  Object.entries(companies).map(([t, c]) => [t, c.name]),
  "MSFT",
);
company.onchange = loadCompany;
start.onchange = () => {
  if (Number(start.value) >= Number(end.value)) end.value = String(Number(start.value) + 1);
  render();
};
end.onchange = () => {
  if (Number(start.value) >= Number(end.value)) start.value = String(Number(end.value) - 1);
  render();
};
for (const id of ["drivers", "flows"])
  byId(id).onclick = () => {
    mode = id;
    for (const key of ["drivers", "flows"]) byId(key).setAttribute("aria-pressed", key === mode);
    render();
  };
byId("download").onclick = () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([selected().c.csv], { type: "text/csv;charset=utf-8" }));
  link.download = company.value + "-annual-usd.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};
byId("how").onclick = () => {
  byId("method").open = true;
};
loadCompany();
new ResizeObserver(draw).observe(byId("plot"));
