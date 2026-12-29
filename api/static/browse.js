"use strict";
// Looking through the data before asking. No model is called here. All text goes
// in with textContent.

let datasets = null;
let openName = null;
let pageNumber = 1;
let latestRequest = 0;

function showView(name) {
  const browsing = name === "browse";
  $("ask-controls").hidden = browsing;
  $("ask-view").hidden = browsing;
  $("browse-view").hidden = !browsing;
  $("nav-ask").setAttribute("aria-pressed", String(!browsing));
  $("nav-browse").setAttribute("aria-pressed", String(browsing));
  if (browsing && !datasets) loadDatasets();
}

async function getJson(url) {
  const response = await fetch(url);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

function browseError(shown) {
  $("browse-error").hidden = !shown;
}

async function loadDatasets() {
  browseError(false);
  try {
    datasets = await getJson("/datasets");
  } catch {
    browseError(true);
    return;
  }
  const list = $("datasets");
  list.replaceChildren();
  for (const dataset of datasets) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "dataset";
    button.dataset.name = dataset.name;
    button.setAttribute("aria-pressed", "false");
    button.append(element("strong", "", dataset.title),
                  element("span", "", dataset.description),
                  element("span", "secondary", `${dataset.period} · ${numberFormat.format(dataset.rows)} satır`));
    button.addEventListener("click", () => openDataset(dataset));
    const item = document.createElement("li");
    item.append(button);
    list.append(item);
  }
}

function fillOptions(select, values, all) {
  select.replaceChildren(new Option(all, ""));
  for (const value of values) select.append(new Option(value, value));
}

function openDataset(dataset) {
  openName = dataset.name;
  for (const button of document.querySelectorAll("#datasets button")) {
    button.setAttribute("aria-pressed", String(button.dataset.name === openName));
  }
  $("dataset-title").textContent = dataset.title;
  $("dataset-row").textContent = dataset.row;

  const examples = $("dataset-examples");
  examples.replaceChildren();
  for (const question of dataset.examples) {
    const button = element("button", "", question);
    button.type = "button";
    button.addEventListener("click", () => askFromData(question));
    const item = document.createElement("li");
    item.append(button);
    examples.append(item);
  }

  fillOptions($("year"), dataset.years, "Bütün yıllar");
  fillOptions($("district"), dataset.districts, "Bütün ilçeler");
  $("district-field").hidden = !dataset.districts.length;
  $("dataset").hidden = false;
  loadPage(1);
  $("dataset").scrollIntoView({ block: "nearest" });
}

async function loadPage(number) {
  const query = new URLSearchParams({ page: number });
  if ($("year").value) query.set("yil", $("year").value);
  if ($("district").value) query.set("ilce", $("district").value);

  // A slow earlier answer must not replace a newer one.
  const request = ++latestRequest;
  $("previous").disabled = $("next").disabled = true;
  $("page-info").textContent = "Yükleniyor…";
  let result;
  try {
    result = await getJson(`/datasets/${openName}?${query}`);
  } catch {
    if (request !== latestRequest) return;
    browseError(true);
    $("page-info").textContent = "";
    return;
  }
  if (request !== latestRequest) return;
  browseError(false);
  pageNumber = result.page;
  drawDataRows(result);
  $("previous").disabled = result.page <= 1;
  $("next").disabled = result.page >= result.pages;
  $("page-info").textContent = result.total
    ? `Sayfa ${numberFormat.format(result.page)} / ${numberFormat.format(result.pages)} · ${numberFormat.format(result.total)} satır`
    : "Bu seçimde kayıt yok.";
}

function drawDataRows(result) {
  const table = $("data-table");
  table.replaceChildren();
  const numeric = result.columns.map((_, index) => isNumberColumn(result, index));
  const header = table.createTHead().insertRow();
  result.columns.forEach((column, index) => {
    const cell = element("th", numeric[index] ? "num" : "", column);
    cell.scope = "col";
    header.append(cell);
  });
  const body = table.createTBody();
  for (const values of result.rows) {
    const row = body.insertRow();
    values.forEach((value, index) => {
      const cell = row.insertCell();
      cell.textContent = formatValue(value, result.columns[index]);
      if (numeric[index]) cell.className = "num";
    });
  }
}

function askFromData(question) {
  showView("ask");
  $("question").value = question;
  window.scrollTo(0, 0);
  if (!$("send").disabled) ask(question);
}

$("nav-ask").addEventListener("click", () => showView("ask"));
$("nav-browse").addEventListener("click", () => showView("browse"));
$("to-browse").addEventListener("click", () => showView("browse"));
$("year").addEventListener("change", () => loadPage(1));
$("district").addEventListener("change", () => loadPage(1));
$("previous").addEventListener("click", () => loadPage(pageNumber - 1));
$("next").addEventListener("click", () => loadPage(pageNumber + 1));
