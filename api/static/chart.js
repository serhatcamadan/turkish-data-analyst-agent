"use strict";
// Charts drawn from the result table by rules, not by the model: the numbers are
// the table's own. All text goes in with textContent.

const MAX_BARS = 30;
const MAX_POINTS = 400;
const SVG = "http://www.w3.org/2000/svg";

// What can be drawn from this result, or null.
function chartPlan(result) {
  if (!result || !result.rows.length || result.truncated) return null;
  const all = result.columns.map((_, index) => index);
  const isTime = (index) => TIME_COLUMN.test(result.columns[index]);
  const values = all.filter((index) => isNumberColumn(result, index) && !isTime(index));
  if (!values.length) return null;

  if (result.rows.length === 1) {
    return values.length <= 4 ? { kind: "stat", values } : null;
  }

  const times = all.filter(isTime);
  const labels = times.length ? times : all.filter((index) => !values.includes(index));
  if (!labels.length) return null;
  const names = result.rows.map((row) => labels.map((i) => formatValue(row[i], result.columns[i])).join(" / "));
  // Repeated labels would mean several series mixed into one.
  if (new Set(names).size !== names.length) return null;

  if (times.length) {
    if (result.rows.length > MAX_POINTS) return null;
    // Year before month, whatever the column order, and oldest first.
    const order = [...times].sort((a, b) => YEAR_COLUMN.test(result.columns[b]) - YEAR_COLUMN.test(result.columns[a]));
    const compare = (a, b) => {
      for (const i of order) {
        if (a.row[i] !== b.row[i]) return a.row[i] < b.row[i] ? -1 : 1;
      }
      return 0;
    };
    const points = result.rows.map((row, i) => ({ row, name: names[i] })).sort(compare);
    return { kind: "line", value: values[0], points };
  }
  if (result.rows.length > MAX_BARS) return null;
  return { kind: "bar", value: values[0], points: result.rows.map((row, i) => ({ row, name: names[i] })) };
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function shape(tag, attributes, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function drawStats(box, result, plan) {
  const stats = element("div", "stats");
  const row = result.rows[0];
  for (const index of plan.values) {
    const column = result.columns[index];
    const stat = element("div");
    stat.append(element("div", "stat-value", formatValue(row[index], column)),
                element("div", "stat-label", columnTitle(column)));
    stats.append(stat);
  }
  box.append(stats);
  // What the number is about, such as the district or the year.
  const about = result.columns
    .map((column, index) => plan.values.includes(index) ? null : `${columnTitle(column)}: ${formatValue(row[index], column)}`)
    .filter(Boolean);
  if (about.length) box.append(element("p", "secondary", about.join(" · ")));
}

function drawBars(box, result, plan) {
  const column = result.columns[plan.value];
  const numbers = plan.points.map((point) => point.row[plan.value] || 0);
  const scale = Math.max(...numbers.map(Math.abs)) || 1;
  const highest = Math.max(...numbers);
  box.append(element("p", "chart-title", columnTitle(column)));
  plan.points.forEach((point, i) => {
    const row = element("div", "bar-row");
    const line = element("div", "bar-line");
    const svg = shape("svg", { "aria-hidden": "true" });
    svg.append(shape("rect", {
      class: numbers[i] === highest ? "bar top" : "bar",
      width: `${(Math.abs(numbers[i]) / scale) * 100}%`, height: "14", rx: "4",
    }));
    line.append(svg, element("span", "bar-value", formatValue(point.row[plan.value], column)));
    row.append(element("div", "bar-label", point.name), line);
    box.append(row);
  });
}

function drawLine(box, result, plan) {
  const column = result.columns[plan.value];
  const points = plan.points.filter((point) => point.row[plan.value] !== null);
  const numbers = points.map((point) => point.row[plan.value]);
  box.append(element("p", "chart-title", columnTitle(column)));
  if (!numbers.length) return;

  // The baseline is zero, so that a small change does not look like a large one.
  const low = Math.min(0, ...numbers);
  const high = Math.max(0, ...numbers) || 1;
  const width = Math.max(box.clientWidth, 260);
  const height = 260;
  const left = 56, right = 16, top = 20, bottom = 28;
  const x = (i) => left + (points.length === 1 ? 0.5 : i / (points.length - 1)) * (width - left - right);
  const y = (value) => top + (1 - (value - low) / (high - low || 1)) * (height - top - bottom);
  const compact = new Intl.NumberFormat("tr-TR", { notation: "compact", maximumFractionDigits: 1 });

  const svg = shape("svg", {
    width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": `${columnTitle(column)}, zamana göre çizgi grafik. Değerler Tablo sekmesinde.`,
  });
  for (let step = 0; step <= 4; step++) {
    const value = low + ((high - low) * step) / 4;
    svg.append(shape("line", { class: "grid", x1: left, x2: width - right, y1: y(value), y2: y(value) }),
               shape("text", { class: "axis", x: left - 8, y: y(value) + 4, "text-anchor": "end" }, compact.format(value)));
  }
  svg.append(shape("polyline", { class: "line", points: numbers.map((value, i) => `${x(i)},${y(value)}`).join(" ") }));

  const every = Math.ceil(points.length / Math.max(2, Math.floor((width - left) / 60)));
  const peak = numbers.indexOf(Math.max(...numbers));
  points.forEach((point, i) => {
    const dot = shape("circle", { class: "dot", cx: x(i), cy: y(numbers[i]), r: points.length > 60 ? 2 : 4 });
    dot.append(shape("title", {}, `${point.name}: ${formatValue(numbers[i], column)}`));
    svg.append(dot);
    if (i % every === 0) {
      svg.append(shape("text", { class: "axis", x: x(i), y: height - 8, "text-anchor": "middle" }, point.name));
    }
    if (i === peak) {
      const anchor = x(i) < width / 4 ? "start" : x(i) > (width * 3) / 4 ? "end" : "middle";
      svg.append(shape("text", { class: "point-value", x: x(i), y: y(numbers[i]) - 8, "text-anchor": anchor },
                       formatValue(numbers[i], column)));
    }
  });
  box.append(svg);
}

function drawChart(box, result, plan) {
  box.replaceChildren();
  const draw = { stat: drawStats, bar: drawBars, line: drawLine }[plan.kind];
  draw(box, result, plan);
}
