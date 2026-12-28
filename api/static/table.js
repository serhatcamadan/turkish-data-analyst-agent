"use strict";
// The sortable table and its CSV export.

let tableData = null;
let shownRows = [];

function compareValues(a, b) {
  if (typeof a === "number" && typeof b === "number") return a - b;
  return String(a).localeCompare(String(b), "tr-TR");
}

function drawRows() {
  const body = document.querySelector("#table tbody");
  body.replaceChildren();
  for (const values of shownRows) {
    const row = body.insertRow();
    values.forEach((value, index) => {
      const cell = row.insertCell();
      cell.textContent = formatValue(value, tableData.columns[index]);
      if (isNumberColumn(tableData, index)) cell.className = "num";
    });
  }
}

function sortBy(index, header) {
  const ascending = header.getAttribute("aria-sort") !== "ascending";
  for (const other of header.parentElement.children) other.removeAttribute("aria-sort");
  header.setAttribute("aria-sort", ascending ? "ascending" : "descending");
  shownRows = [...tableData.rows].sort((a, b) => {
    // Empty values stay at the bottom in both directions.
    if (a[index] === null || b[index] === null) return (a[index] === null) - (b[index] === null);
    return ascending ? compareValues(a[index], b[index]) : compareValues(b[index], a[index]);
  });
  drawRows();
}

function drawTable(result) {
  tableData = result;
  shownRows = result.rows;
  const table = document.getElementById("table");
  table.replaceChildren();
  const header = table.createTHead().insertRow();
  result.columns.forEach((column, index) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    if (isNumberColumn(result, index)) cell.className = "num";
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = columnTitle(column);
    button.addEventListener("click", () => sortBy(index, cell));
    cell.append(button);
    header.append(cell);
  });
  table.createTBody();
  drawRows();
}

// For a Turkish spreadsheet: semicolons, decimal commas, a byte order mark.
function csvField(value) {
  if (value === null) return "";
  let text = typeof value === "number" ? String(value).replace(".", ",") : String(value);
  // A text starting like this would run as a formula in a spreadsheet.
  if (typeof value !== "number" && /^[=+\-@\t\r]/.test(text)) text = "'" + text;
  return /[;"\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function downloadCsv() {
  const lines = [tableData.columns.map(columnTitle), ...shownRows];
  const csv = lines.map((line) => line.map(csvField).join(";")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" }));
  link.download = "izmir-su.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}
