"use strict";
// Everything from the server is put on the page with textContent: it is text,
// written by a model, and must never be read as HTML.

const $ = (id) => document.getElementById(id);
const TABS = ["chart", "table", "sql"];
const SQL_KEYWORDS = new Set(("select from where group by order having limit with as and or not in is null on " +
  "join left right full inner outer union all distinct case when then else end between like ilike " +
  "desc asc over partition using nulls last first").split(" "));

let current = { result: null, plan: null, sql: "" };

// --- SQL ---

function showSql(sql) {
  const code = $("sql");
  code.replaceChildren();
  // Comments, strings, quoted names, words, numbers, anything else.
  const tokens = sql.match(/--[^\n]*|'(?:[^']|'')*'?|"[^"]*"?|[\p{L}_][\p{L}\p{N}_]*|\d+(?:\.\d+)?|[\s\S]/gu) || [];
  for (const token of tokens) {
    const kind = SQL_KEYWORDS.has(token.toLowerCase()) ? "sql-keyword"
      : token.startsWith("'") ? "sql-string"
      : /^\d/.test(token) ? "sql-number" : "";
    if (!kind) {
      code.append(token);
      continue;
    }
    const span = document.createElement("span");
    span.className = kind;
    span.textContent = token;
    code.append(span);
  }
}

// --- Tabs ---

function availableTabs() {
  return TABS.filter((name) => !$(`tab-${name}`).hidden);
}

function selectTab(name) {
  for (const other of TABS) {
    const selected = other === name;
    $(`tab-${other}`).setAttribute("aria-selected", String(selected));
    $(`tab-${other}`).tabIndex = selected ? 0 : -1;
    $(`panel-${other}`).hidden = !selected;
  }
  // Drawn when visible: the line chart needs the width of its box.
  if (name === "chart") drawChart($("chart"), current.result, current.plan);
}

for (const name of TABS) {
  $(`tab-${name}`).addEventListener("click", () => selectTab(name));
  $(`tab-${name}`).addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const tabs = availableTabs();
    const next = tabs[(tabs.indexOf(name) + step + tabs.length) % tabs.length];
    selectTab(next);
    $(`tab-${next}`).focus();
  });
}

// --- States ---

function showState(name) {
  for (const id of ["empty", "loading", "error", "result"]) $(id).hidden = id !== name;
}

function showError(text) {
  $("error-text").textContent = text;
  showState("error");
}

function show(reply) {
  const unanswerable = reply.status === "not_in_data";
  const failed = reply.status === null;
  $("result-title").textContent = unanswerable ? "Bu soru verilerle yanıtlanamıyor" : failed ? "Cevaplanamadı" : "";
  $("result-title").hidden = !(unanswerable || failed);
  $("badge").textContent = "Dikkat: karşılaştırılan verilerin kapsamı farklı";
  $("badge").hidden = reply.status !== "scope_warning";
  $("result").classList.toggle("notice", unanswerable || failed);

  current = { result: reply.table, plan: chartPlan(reply.table), sql: reply.sql || "" };
  $("views").hidden = !reply.table;
  if (reply.table) {
    drawTable(reply.table);
    showSql(current.sql);
    $("copied").textContent = "";
    $("truncated").hidden = !reply.table.truncated;
    $("tab-chart").hidden = !current.plan;
  }

  const answer = $("answer");
  answer.textContent = reply.answer;
  // Short when there is a table to look at; the rest is one click away.
  answer.classList.toggle("clamped", Boolean(reply.table));
  $("more").setAttribute("aria-expanded", "false");
  $("more").textContent = "Devamını göster";

  showState("result");
  $("more").hidden = !(reply.table && answer.scrollHeight > answer.clientHeight + 1);
  if (reply.table) selectTab(current.plan ? "chart" : "table");
  $("result").focus({ preventScroll: true });
  $("result").scrollIntoView({ block: "nearest" });
}

function setBusy(busy) {
  for (const button of document.querySelectorAll("#form button, #examples button")) button.disabled = busy;
}

async function ask(question) {
  setBusy(true);
  showState("loading");
  try {
    let response, reply;
    try {
      response = await fetch("/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      reply = await response.json();
    } catch (problem) {
      console.error(problem);
      showError("Sunucuya ulaşılamadı. Bağlantınızı kontrol edip tekrar deneyin.");
      return;
    }
    if (!response.ok) {
      showError(reply.error);
      return;
    }
    try {
      show(reply);
    } catch (problem) {
      console.error(problem);
      showError("Cevap geldi ama ekranda gösterilemedi. Sayfayı yenileyip tekrar deneyin.");
    }
  } finally {
    setBusy(false);
  }
}

// --- Events ---

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!$("send").disabled) ask($("question").value);
});

$("question").addEventListener("keydown", (event) => {
  // isComposing: Enter is still choosing a character in an input method.
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  $("form").requestSubmit();
});

for (const button of $("examples").querySelectorAll("button")) {
  button.addEventListener("click", () => {
    $("question").value = button.textContent;
    ask(button.textContent);
  });
}

$("more").addEventListener("click", () => {
  const open = !$("answer").classList.toggle("clamped");
  $("more").setAttribute("aria-expanded", String(open));
  $("more").textContent = open ? "Daha az göster" : "Devamını göster";
});

$("csv").addEventListener("click", downloadCsv);

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(current.sql);
    $("copied").textContent = "Kopyalandı";
  } catch {
    $("copied").textContent = "Kopyalanamadı";
  }
});

function themeLabel() {
  $("theme").textContent = document.documentElement.dataset.theme === "dark" ? "Açık tema" : "Koyu tema";
}

$("theme").addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem("theme", theme);
  } catch {
    // Not saved; the choice holds until the page is closed.
  }
  themeLabel();
});
themeLabel();

window.addEventListener("resize", () => {
  if (current.plan && current.plan.kind === "line" && !$("panel-chart").hidden && !$("result").hidden && !$("ask-view").hidden) {
    drawChart($("chart"), current.result, current.plan);
  }
});
