"use strict";
// Questions are written by strangers and answers by a model: textContent only.

const STATUS = { answer: "Cevaplandı", not_in_data: "Veride yok", scope_warning: "Kapsam uyarısı" };
let records = [];

function line(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function draw() {
  const wanted = document.getElementById("search").value.toLocaleLowerCase("tr-TR");
  const list = document.getElementById("records");
  list.replaceChildren();
  for (const record of records) {
    const text = `${record.question || ""} ${record.reason || ""}`.toLocaleLowerCase("tr-TR");
    if (!text.includes(wanted)) continue;
    const item = line("li", "card", "");
    const when = new Date(record.recorded_at).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul" });
    const state = record.failure ? `Cevaplanamadı (${record.failure})` : STATUS[record.status] || "–";
    const cost = record.cost_usd ? ` · ${record.cost_usd.toFixed(5)} $` : "";
    item.append(line("p", "secondary", `${when} · ${state}${cost}`),
                line("p", "asked", record.question || ""));
    if (record.reason) item.append(line("p", "replied", record.reason));
    if (record.sql) item.append(line("pre", "", record.sql));
    list.append(item);
  }
}

async function load() {
  const totals = document.getElementById("totals");
  try {
    const response = await fetch("/admin/log");
    if (!response.ok) throw new Error();
    const body = await response.json();
    records = body.records;
    totals.textContent = `Son 24 saat: ${body.day} soru, ${body.day_cost_usd.toFixed(4)} $ · ` +
      `Toplam: ${body.total} soru, ${body.total_cost_usd.toFixed(4)} $ · En yeni ${records.length} kayıt gösteriliyor`;
    draw();
  } catch {
    totals.textContent = "Kayıtlar yüklenemedi. Sayfayı yenileyin.";
  }
}

document.getElementById("search").addEventListener("input", draw);
document.getElementById("refresh").addEventListener("click", load);
load();
