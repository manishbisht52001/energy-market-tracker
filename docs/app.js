/* Static Energy Desk. Reads market.json and draws the charts. No build step. */

const RANGES = [
  { id: "3M", label: "3M", days: 93 },
  { id: "6M", label: "6M", days: 185 },
  { id: "1Y", label: "1Y", days: 366 },
  { id: "2Y", label: "2Y", days: 740 },
];

const PRESETS = [
  {
    id: "futures",
    label: "Futures",
    ids: ["brent", "wti"],
    note: "Front-month ICE Brent and NYMEX WTI.",
  },
  {
    id: "spots",
    label: "Official spots",
    ids: ["brent_spot", "wti_spot"],
    note: "EIA spot prices. These publish with a lag of a few business days.",
  },
  {
    id: "basis",
    label: "Brent future vs spot",
    ids: ["brent", "brent_spot"],
    note: "The future is the live benchmark. The spot line waits for the EIA print.",
  },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const state = { range: "1Y", preset: "futures", data: null };

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function safeColor(color) {
  return /^#[0-9a-fA-F]{6}$/.test(color || "") ? color : "#e4b15a";
}

function prettyDate(iso) {
  if (!iso) return "—";
  const [year, month, day] = iso.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]} ${year}`;
}

function shortDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]} '${String(year).slice(2)}`;
}

function toEpoch(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, day);
}

function epochToIso(epoch) {
  const dt = new Date(epoch);
  const month = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const day = String(dt.getUTCDate()).padStart(2, "0");
  return `${dt.getUTCFullYear()}-${month}-${day}`;
}

function addIsoDays(iso, days) {
  const dt = new Date(toEpoch(iso));
  dt.setUTCDate(dt.getUTCDate() + days);
  return epochToIso(dt.getTime());
}

function tone(pct) {
  if (pct == null || Math.abs(pct) < 0.05) return "flat";
  return pct > 0 ? "up" : "down";
}

function formatPct(pct) {
  if (pct == null || Number.isNaN(pct)) return "—";
  const sign = pct > 0.049 ? "+" : pct < -0.049 ? "−" : "";
  return `${sign}${Math.abs(pct).toFixed(1)}%`;
}

function formatNumber(value, decimals, style) {
  if (value == null || Number.isNaN(value)) return "—";
  const body = Number(value).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return style === "usd" ? `$${body}` : body;
}

function seriesById(id) {
  return state.data.series.find((item) => item.id === id) || null;
}

function gapDays(series) {
  return series && series.frequency === "weekly" ? 14 : 6;
}

function clip(points, start, end) {
  return (points || []).filter((point) => point[0] >= start && point[0] <= end);
}

function windowFor(lines, days) {
  const ends = lines.flatMap((line) => (line.raw.length ? [line.raw[line.raw.length - 1][0]] : []));
  if (!ends.length) return null;
  const end = ends.sort().at(-1);
  return { start: addIsoDays(end, -days), end };
}

function sparkline(points, color) {
  if (!points || points.length < 2) return null;
  const end = points[points.length - 1][0];
  const recent = clip(points, addIsoDays(end, -140), end);
  if (recent.length < 2) return null;
  const width = 160;
  const height = 36;
  const pad = 2;
  const values = recent.map((point) => point[1]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const coords = recent.map((point, index) => {
    const x = pad + (index / (recent.length - 1)) * (width - pad * 2);
    const y = pad + (1 - (point[1] - min) / span) * (height - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "spark");
  svg.setAttribute("aria-hidden", "true");
  const poly = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
  poly.setAttribute("points", coords.join(" "));
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", safeColor(color));
  poly.setAttribute("stroke-width", "1.6");
  poly.setAttribute("stroke-linejoin", "round");
  poly.setAttribute("stroke-linecap", "round");
  svg.appendChild(poly);
  return svg;
}

function renderQuote(series, compact) {
  const card = el(compact ? "article" : "article", compact ? "official" : "quote");
  card.title = series.description || "";
  const header = el("header", "quote-top");
  header.append(el("h3", null, series.short), el("span", "src", series.source_short || ""));
  card.append(header);
  if (series.last == null) {
    card.append(el("p", "missing", "No print"));
    return card;
  }
  card.append(el("p", "px", formatNumber(series.last, series.decimals, series.style)));
  const day = el("p", `chg ${tone(series.change_1d_pct)}`);
  if (series.change_1d_pct == null) {
    day.textContent = `${formatPct(series.change_1w_pct)} week`;
    day.className = `chg ${tone(series.change_1w_pct)}`;
  } else {
    day.textContent = `${formatPct(series.change_1d_pct)} day`;
  }
  const sub = el("p", "subchg");
  if (series.change_1d_pct != null) {
    sub.append(el("span", tone(series.change_1w_pct), `${formatPct(series.change_1w_pct)} week`));
  }
  sub.append(el("span", tone(series.change_1m_pct), `${formatPct(series.change_1m_pct)} month`));
  card.append(day, sub);
  const spark = sparkline(series.points, series.color);
  if (spark) card.append(spark);
  card.append(el("p", "asof", prettyDate(series.as_of)));
  return card;
}

function renderQuotes() {
  const quotes = document.getElementById("quotes");
  const official = document.getElementById("official");
  quotes.replaceChildren();
  official.replaceChildren();
  for (const series of state.data.series) {
    if (series.card === "primary") quotes.append(renderQuote(series, false));
    if (series.card === "official") official.append(renderQuote(series, true));
  }
}

function renderTable() {
  const body = document.getElementById("table-body");
  body.replaceChildren();
  for (const series of state.data.series) {
    const row = document.createElement("tr");
    const name = document.createElement("th");
    name.scope = "row";
    name.append(el("span", "name", series.name), el("span", "instr-unit", series.unit));
    row.append(name);
    const cells = [
      formatNumber(series.last, series.decimals, series.style),
      prettyDate(series.as_of),
    ];
    for (const value of cells) row.append(el("td", null, value));
    for (const pct of [series.change_1d_pct, series.change_1w_pct, series.change_1m_pct]) {
      row.append(el("td", tone(pct), formatPct(pct)));
    }
    const source = document.createElement("td");
    const link = el("a", null, series.source_symbol || series.source);
    link.href = series.source_url;
    link.rel = "noreferrer";
    source.append(link);
    row.append(source);
    body.append(row);
  }
}

function renderHeader() {
  const data = state.data;
  document.getElementById("headline").textContent = data.headline || "Energy markets";
  document.getElementById("summary").textContent = data.summary || "";
  document.getElementById("methodology").textContent = data.methodology || "";
  document.title = `${data.headline || "The Energy Desk"} · The Energy Desk`;
  const asof = document.getElementById("asof");
  asof.textContent = data.as_of ? `As of ${prettyDate(data.as_of)}` : "No saved prices yet";
  const basis = document.getElementById("spread-basis");
  const spreadLast = document.getElementById("spread-last");
  if (data.spread) {
    basis.textContent = data.spread.basis;
    const pct = formatPct(data.spread.change_1w_pct);
    spreadLast.textContent = `${formatNumber(data.spread.last, 2, "usd")}  ${pct} week`;
    spreadLast.className = `spread-last ${tone(data.spread.change_1w_pct)}`;
  } else {
    basis.textContent = "Not enough overlapping Brent and WTI closes.";
    spreadLast.textContent = "";
  }
}

function linesFrom(ids) {
  return ids
    .map((id) => seriesById(id))
    .filter((series) => series && series.points && series.points.length)
    .map((series) => ({
      name: series.short,
      color: safeColor(series.color),
      raw: series.points,
      maxGapDays: gapDays(series),
      decimals: series.decimals,
      unit: series.unit,
      style: series.style,
    }));
}

function activeRange() {
  return RANGES.find((item) => item.id === state.range) || RANGES[2];
}

function renderControls() {
  const presets = document.getElementById("presets");
  const ranges = document.getElementById("ranges");
  presets.replaceChildren();
  ranges.replaceChildren();
  for (const preset of PRESETS) {
    const button = el("button", null, preset.label);
    button.type = "button";
    button.dataset.preset = preset.id;
    button.setAttribute("aria-pressed", String(preset.id === state.preset));
    button.addEventListener("click", () => {
      state.preset = preset.id;
      syncPressed();
      drawAll();
    });
    presets.append(button);
  }
  for (const range of RANGES) {
    const button = el("button", null, range.label);
    button.type = "button";
    button.dataset.range = range.id;
    button.setAttribute("aria-pressed", String(range.id === state.range));
    button.addEventListener("click", () => {
      state.range = range.id;
      syncPressed();
      drawAll();
    });
    ranges.append(button);
  }
  syncNote();
}

function syncPressed() {
  document.querySelectorAll("[data-preset]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.preset === state.preset));
  });
  document.querySelectorAll("[data-range]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.range === state.range));
  });
  syncNote();
}

function syncNote() {
  const preset = PRESETS.find((item) => item.id === state.preset) || PRESETS[0];
  document.getElementById("chart-note").textContent = preset.note;
}

function renderLegend(elementId, lines) {
  const legend = document.getElementById(elementId);
  if (!legend) return;
  legend.replaceChildren();
  for (const line of lines) {
    const item = el("span");
    const swatch = el("i", "swatch");
    swatch.style.background = line.color;
    const last = line.points.length ? line.points[line.points.length - 1][1] : null;
    item.append(swatch, document.createTextNode(`${line.name} ${formatNumber(last, line.decimals, line.style)}`));
    legend.append(item);
  }
}

function fitCanvas(canvas) {
  const rect = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  const width = Math.max(1, rect.width);
  const height = Math.max(1, rect.height);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return { ctx, width, height };
}

function axisDecimals(span) {
  if (span < 0.5) return 3;
  if (span < 5) return 2;
  if (span < 40) return 1;
  return 0;
}

function drawChart(canvas, tip, spec) {
  const { ctx, width, height } = fitCanvas(canvas);
  ctx.clearRect(0, 0, width, height);
  const plot = { left: 54, right: 12, top: 12, bottom: 28 };
  plot.width = Math.max(10, width - plot.left - plot.right);
  plot.height = Math.max(10, height - plot.top - plot.bottom);
  const prepared = spec.lines
    .map((line) => ({ ...line, points: clip(line.raw, spec.start, spec.end) }))
    .filter((line) => line.points.length);
  canvas._spec = { ...spec, lines: prepared, plot, width, height };
  if (!prepared.length) {
    ctx.fillStyle = "#8f877c";
    ctx.font = "14px Outfit, sans-serif";
    ctx.fillText("No prices in this range.", plot.left, plot.top + 24);
    canvas.setAttribute("aria-label", "No prices in this range");
    return;
  }
  const epochs = prepared.flatMap((line) => line.points.map((point) => toEpoch(point[0])));
  const values = prepared.flatMap((line) => line.points.map((point) => point[1]));
  let minValue = Math.min(...values);
  let maxValue = Math.max(...values);
  const allPositive = minValue >= 0;
  if (spec.fill) {
    minValue = Math.min(minValue, 0);
    maxValue = Math.max(maxValue, 0);
  }
  const pad = (maxValue - minValue) * 0.1 || Math.abs(maxValue) * 0.05 || 1;
  minValue -= pad;
  maxValue += pad;
  // A price that never went negative should not grow a negative axis just
  // because of headroom. The spread chart keeps zero as its baseline.
  if (allPositive) minValue = spec.fill ? 0 : Math.max(0, minValue);
  const minEpoch = Math.min(...epochs);
  const maxEpoch = Math.max(...epochs);
  const spanEpoch = maxEpoch - minEpoch || 1;
  const xOf = (iso) => plot.left + ((toEpoch(iso) - minEpoch) / spanEpoch) * plot.width;
  const yOf = (value) => plot.top + (1 - (value - minValue) / (maxValue - minValue)) * plot.height;
  canvas._spec.xOf = xOf;
  canvas._spec.minEpoch = minEpoch;
  canvas._spec.maxEpoch = maxEpoch;

  ctx.save();
  ctx.beginPath();
  ctx.rect(plot.left, plot.top, plot.width, plot.height);
  ctx.clip();

  const ticks = 4;
  ctx.font = '12px "IBM Plex Mono", ui-monospace, monospace';
  ctx.lineWidth = 1;
  const decimals = axisDecimals(maxValue - minValue);
  for (let index = 0; index < ticks; index += 1) {
    const value = minValue + ((maxValue - minValue) * index) / (ticks - 1);
    const y = yOf(value);
    ctx.strokeStyle = "rgba(244, 239, 230, 0.08)";
    ctx.beginPath();
    ctx.moveTo(plot.left, y);
    ctx.lineTo(plot.left + plot.width, y);
    ctx.stroke();
  }
  if (minValue < 0 && maxValue > 0) {
    ctx.strokeStyle = "rgba(244, 239, 230, 0.35)";
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    ctx.moveTo(plot.left, yOf(0));
    ctx.lineTo(plot.left + plot.width, yOf(0));
    ctx.stroke();
    ctx.setLineDash([]);
  }

  for (const line of prepared) {
    ctx.beginPath();
    let previous = null;
    for (const point of line.points) {
      const gap = previous ? (toEpoch(point[0]) - toEpoch(previous[0])) / 86400000 : 0;
      const x = xOf(point[0]);
      const y = yOf(point[1]);
      if (!previous || gap > line.maxGapDays) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      previous = point;
    }
    if (spec.fill) {
      ctx.lineTo(xOf(line.points[line.points.length - 1][0]), yOf(0));
      ctx.lineTo(xOf(line.points[0][0]), yOf(0));
      ctx.closePath();
      ctx.fillStyle = line.color;
      ctx.globalAlpha = 0.16;
      ctx.fill();
      ctx.globalAlpha = 1;
    }
    ctx.beginPath();
    previous = null;
    for (const point of line.points) {
      const gap = previous ? (toEpoch(point[0]) - toEpoch(previous[0])) / 86400000 : 0;
      const x = xOf(point[0]);
      const y = yOf(point[1]);
      if (!previous || gap > line.maxGapDays) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      previous = point;
    }
    ctx.strokeStyle = line.color;
    ctx.lineWidth = 1.8;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.stroke();
    const last = line.points[line.points.length - 1];
    ctx.fillStyle = line.color;
    ctx.beginPath();
    ctx.arc(xOf(last[0]), yOf(last[1]), 2.4, 0, Math.PI * 2);
    ctx.fill();
  }

  if (spec.hoverEpoch != null) {
    const iso = epochToIso(spec.hoverEpoch);
    const x = xOf(iso);
    ctx.strokeStyle = "rgba(244, 239, 230, 0.45)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x, plot.top);
    ctx.lineTo(x, plot.top + plot.height);
    ctx.stroke();
    for (const line of prepared) {
      const match = line.points.find((point) => point[0] === iso);
      if (!match) continue;
      ctx.fillStyle = line.color;
      ctx.beginPath();
      ctx.arc(x, yOf(match[1]), 3.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();

  ctx.fillStyle = "#8f877c";
  ctx.font = '11px "IBM Plex Mono", ui-monospace, monospace';
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let index = 0; index < ticks; index += 1) {
    const value = minValue + ((maxValue - minValue) * index) / (ticks - 1);
    ctx.fillText(value.toFixed(decimals), plot.left - 8, yOf(value));
  }
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  const labelEpochs = [minEpoch, minEpoch + spanEpoch / 2, maxEpoch];
  // Three dates fit a wide chart. On the small dollar and equity charts they collide.
  const showMiddle = plot.width > 280;
  labelEpochs.forEach((epoch, index) => {
    if (index === 1 && !showMiddle) return;
    const label = shortDate(epochToIso(epoch));
    const x = plot.left + (index / 2) * plot.width;
    ctx.textAlign = index === 0 ? "left" : index === 2 ? "right" : "center";
    ctx.fillText(label, x, height - 8);
  });

  const names = prepared.map((line) => line.name).join(" and ");
  const endLabel = prepared[0].points[prepared[0].points.length - 1][0];
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", `${names} through ${prettyDate(endLabel)}`);
  if (tip && spec.hoverEpoch == null) tip.classList.remove("show");
}

function bindChart(canvas, tip, redraw) {
  canvas._redraw = redraw;
  canvas.addEventListener("mousemove", (event) => {
    const spec = canvas._spec;
    if (!spec || !spec.lines.length || !spec.plot) return;
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    if (x < spec.plot.left || x > spec.plot.left + spec.plot.width) {
      spec.hoverEpoch = null;
      redraw();
      tip.classList.remove("show");
      return;
    }
    const ratio = (x - spec.plot.left) / spec.plot.width;
    const epoch = spec.minEpoch + ratio * (spec.maxEpoch - spec.minEpoch);
    let snapped = null;
    let best = Infinity;
    for (const line of spec.lines) {
      for (const point of line.points) {
        const distance = Math.abs(toEpoch(point[0]) - epoch);
        if (distance < best) {
          best = distance;
          snapped = point;
        }
      }
    }
    if (!snapped) return;
    spec.hoverEpoch = toEpoch(snapped[0]);
    redraw();
    const fresh = canvas._spec;
    const iso = snapped[0];
    tip.replaceChildren(el("div", "tip-date", prettyDate(iso)));
    for (const line of fresh.lines) {
      const match = line.points.find((point) => point[0] === iso);
      if (!match) continue;
      tip.append(el("div", null, `${line.name}  ${formatNumber(match[1], line.decimals, line.style)}`));
    }
    tip.classList.add("show");
    const tipWidth = tip.offsetWidth || 160;
    let left = x + 14;
    if (left + tipWidth > rect.width - 8) left = x - tipWidth - 14;
    tip.style.left = `${Math.max(8, left)}px`;
    tip.style.top = `${Math.max(8, y - 28)}px`;
  });
  canvas.addEventListener("mouseleave", () => {
    if (canvas._spec) canvas._spec.hoverEpoch = null;
    redraw();
    tip.classList.remove("show");
  });
}

function drawSet(canvasId, tipId, legendId, lines, fill) {
  const range = activeRange();
  const frame = windowFor(lines, range.days);
  const canvas = document.getElementById(canvasId);
  const hover = canvas._spec ? canvas._spec.hoverEpoch : null;
  const spec = {
    lines,
    start: frame ? frame.start : "1900-01-01",
    end: frame ? frame.end : "1900-01-01",
    fill,
    hoverEpoch: hover,
  };
  drawChart(canvas, document.getElementById(tipId), spec);
  if (legendId) {
    const prepared = (canvas._spec && canvas._spec.lines) || [];
    renderLegend(legendId, prepared);
  }
}

function drawAll() {
  if (!state.data) return;
  const preset = PRESETS.find((item) => item.id === state.preset) || PRESETS[0];
  drawSet("chart", "chart-tip", "legend", linesFrom(preset.ids), false);
  drawSet("gas-chart", "gas-tip", "gas-legend", linesFrom(["hh"]), false);
  drawSet("products-chart", "products-tip", "products-legend", linesFrom(["rbob", "heat"]), false);
  const spread = state.data.spread;
  const spreadLines = spread && spread.points && spread.points.length
    ? [{
        name: "Spread",
        color: safeColor(spread.color),
        raw: spread.points,
        maxGapDays: 6,
        decimals: 2,
        unit: "USD/bbl",
        style: "usd",
      }]
    : [];
  drawSet("spread-chart", "spread-tip", null, spreadLines, true);
  drawSet("dxy-chart", "dxy-tip", null, linesFrom(["dxy"]), false);
  drawSet("xle-chart", "xle-tip", null, linesFrom(["xle"]), false);
  const dxy = seriesById("dxy");
  const xle = seriesById("xle");
  if (dxy && dxy.last != null) {
    document.getElementById("dxy-label").textContent = `Dollar index  ${formatNumber(dxy.last, dxy.decimals, dxy.style)}`;
  }
  if (xle && xle.last != null) {
    document.getElementById("xle-label").textContent = `XLE  ${formatNumber(xle.last, xle.decimals, xle.style)}`;
  }
}

function mount() {
  const pairs = [
    ["chart", "chart-tip"],
    ["gas-chart", "gas-tip"],
    ["products-chart", "products-tip"],
    ["spread-chart", "spread-tip"],
    ["dxy-chart", "dxy-tip"],
    ["xle-chart", "xle-tip"],
  ];
  for (const [canvasId, tipId] of pairs) {
    bindChart(document.getElementById(canvasId), document.getElementById(tipId), drawAll);
  }
  window.addEventListener("resize", drawAll);
}

function showError(message) {
  document.getElementById("headline").textContent = "Data is not available";
  document.getElementById("summary").textContent = message;
  document.getElementById("asof").textContent = "";
}

async function init() {
  try {
    const response = await fetch("market.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.data = await response.json();
    renderHeader();
    renderQuotes();
    renderTable();
    renderControls();
    mount();
    drawAll();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(drawAll);
  } catch (error) {
    showError(
      "market.json did not load. From the repository root run python -m energy_tracker update, then serve the docs folder."
    );
  }
}

init();
