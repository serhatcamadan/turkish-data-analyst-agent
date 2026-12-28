"use strict";
// How values and column names are shown. Column names are whatever the model's
// SQL called them, so the Turkish titles are a best effort, word by word.

const WORDS = {
  yil: "yıl", ay: "ay", ilce: "ilçe", mahalle: "mahalle", abone: "abone", abonelik: "abonelik",
  sayisi: "sayısı", sayi: "sayı", adedi: "adedi", adet: "adet", tipi: "tipi", turu: "türü",
  grubu: "grubu", tuketim: "tüketim", tuketimi: "tüketimi", uretim: "üretim", uretimi: "üretimi",
  toplam: "toplam", ortalama: "ortalama", kaynak: "kaynak", fiyat: "fiyat", fiyati: "fiyatı",
  su: "su", atiksu: "atıksu", artis: "artış", degisim: "değişim", pay: "pay", payi: "payı",
  basi: "başı", gunluk: "günlük", litre: "litre", tarihi: "tarihi", gecerlilik: "geçerlilik",
  kademe: "kademe", alt: "alt", ust: "üst", fark: "fark", oran: "oran",
};
const UNITS = { m3: "(m³)", yuzde: "(%)", tl: "(TL)" };
const TIME_COLUMN = /^(yil|yıl|ay|year|month|.*tarihi?|.*_yili?)$/i;
const YEAR_COLUMN = /^(yil|yıl|year|.*_yili?)$/i;

const numberFormat = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 3 });

function columnTitle(name) {
  if (/^count/i.test(name)) return "Sayı";
  const words = [];
  const units = [];
  for (const part of String(name).split("_")) {
    const key = part.toLowerCase();
    if (UNITS[key]) units.push(UNITS[key]);
    else if (part) words.push(WORDS[key] || part);
  }
  const title = [...words, ...units].join(" ") || String(name);
  return title.charAt(0).toLocaleUpperCase("tr-TR") + title.slice(1);
}

// A year is written without a thousands separator.
function formatValue(value, column) {
  if (value === null) return "–";
  if (typeof value !== "number") return String(value);
  return YEAR_COLUMN.test(column) ? String(value) : numberFormat.format(value);
}

function isNumberColumn(result, index) {
  const values = result.rows.map((row) => row[index]).filter((value) => value !== null);
  return values.length > 0 && values.every((value) => typeof value === "number");
}
