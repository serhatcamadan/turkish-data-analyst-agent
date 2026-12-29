"""The data a visitor can look through before asking anything.

No SQL comes from the visitor: the queries are fixed here, the table is one of
the four names below, and the filter values go in as parameters.
"""

from pathlib import Path

from safety.connection import connect_readonly
from safety.execute import to_cell

PAGE_SIZE = 50
# Far enough to leaf through; the filters are the way to reach a given row.
MAX_PAGE = 1000

# Written for someone who has never seen the data. The model does not see this.
DATASETS = {
    "tuketim": {
        "title": "Su tüketimi",
        "description": "Hangi ilçe ve mahallede, hangi ay, ne kadar su kullanıldı.",
        "period": "2014 – Eylül 2024",
        "row": "Bir satır: bir mahallede, bir ayda, bir abone tipinin toplam kullanımı.",
        "columns": {
            "yil": "Yıl", "ay": "Ay", "ilce": "İlçe", "mahalle": "Mahalle",
            "abonelik_grubu": "Abone grubu (konut, sanayi…)",
            "abonelik_turu": "Su mu, atıksu mu", "abone_tipi": "Ayrıntılı abone tipi",
            "abone_adedi": "Abone sayısı", "toplam_tuketim_m3": "Toplam tüketim (m³)",
        },
        "examples": [
            "2023'te en çok su tüketen 5 ilçe hangisi?",
            "Karşıyaka'da konut su tüketimi yıllara göre nasıl değişti?",
        ],
        "year": "yil",
        "district": "ilce",
        "order": "yil DESC, ay DESC, ilce, mahalle, abone_tipi, abonelik_turu",
    },
    "abone": {
        "title": "Abone sayıları",
        "description": "Her ilçede, yıllara göre kaç su abonesi var.",
        "period": "2007 – 2023",
        "row": "Bir satır: bir ilçede, bir yılda, bir abone tipinin abonelerinin bir bölümü. "
               "Toplamı bulmak için satırlar toplanır.",
        "columns": {
            "yil": "Yıl", "ilce": "İlçe", "abone_tipi": "Abone tipi",
            "abone_sayisi": "Abone sayısı",
        },
        "examples": [
            "2023'te en çok abonesi olan ilçe hangisi?",
            "İzmir'deki toplam abone sayısı yıllara göre nasıl arttı?",
        ],
        "year": "yil",
        "district": "ilce",
        "order": "yil DESC, ilce, abone_tipi",
    },
    "tarife": {
        "title": "Su fiyatları",
        "description": "Suyun ve atıksuyun birim fiyatı, hangi tarihten itibaren geçerli.",
        "period": "Fiyatın yürürlüğe girdiği tarihe göre",
        "row": "Bir satır: bir abone tipinin bir tüketim kademesi için fiyat.",
        "columns": {
            "gecerlilik_tarihi": "Geçerlilik tarihi", "tur": "Tür",
            "abone_tipi": "Abone tipi", "kademe": "Tüketim kademesi",
            "kademe_alt_m3": "Kademe alt sınırı (m³)", "kademe_ust_m3": "Kademe üst sınırı (m³)",
            "su_fiyati": "Su fiyatı (TL/m³)", "atiksu_fiyati": "Atıksu fiyatı (TL/m³)",
        },
        "examples": [
            "Güncel konut su fiyatı kademelere göre ne kadar?",
            "Konut su fiyatı yıllar içinde nasıl değişti?",
        ],
        "year": "year(gecerlilik_tarihi)",
        "district": None,
        "order": "gecerlilik_tarihi DESC, tur, abone_tipi, kademe_alt_m3",
    },
    "uretim": {
        "title": "Su üretimi",
        "description": "Barajlardan, kuyulardan ve arıtma tesislerinden her ay ne kadar su elde edildi. "
                       "İlçe ayrımı yoktur.",
        "period": "2009 – 2025 (2025'te 11 ay)",
        "row": "Bir satır: bir kaynağın bir aydaki üretimi.",
        "columns": {"yil": "Yıl", "ay": "Ay", "kaynak": "Kaynak", "uretim_m3": "Üretim (m³)"},
        "examples": [
            "2023'te üretilen su aylara göre nasıl değişti?",
            "2024'te en çok su hangi kaynaktan üretildi?",
        ],
        "year": "yil",
        "district": None,
        "order": "yil DESC, ay DESC, kaynak",
    },
}


def overview(db_path: Path) -> list[dict]:
    """What each dataset is, how big it is and what it can be filtered by."""
    result = []
    with connect_readonly(db_path) as con:
        for name, dataset in DATASETS.items():
            years = con.execute(
                f"SELECT DISTINCT {dataset['year']} FROM {name} ORDER BY 1 DESC").fetchall()
            districts = []
            if dataset["district"]:
                districts = con.execute(
                    f"SELECT DISTINCT {dataset['district']} AS d FROM {name} "
                    "WHERE d IS NOT NULL").fetchall()
            shown = {key: dataset[key]
                     for key in ("title", "description", "period", "row", "examples")}
            result.append(shown | {
                "name": name,
                "rows": con.execute(f"SELECT count(*) FROM {name}").fetchone()[0],
                "columns": [{"name": c, "title": t} for c, t in dataset["columns"].items()],
                "years": [year for (year,) in years if year is not None],
                "districts": sorted((d for (d,) in districts), key=turkish_order),
            })
    return result


def turkish_order(text: str) -> list[int]:
    """Python would put Ç, İ, Ö, Ş and Ü after Z."""
    alphabet = "ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZ"
    return [alphabet.find(letter) for letter in text]


def page(db_path: Path, name: str, number: int, year: int | None, district: str | None) -> dict:
    """One page of rows, newest first. The caller has checked that name is known."""
    dataset = DATASETS[name]
    conditions, values = [], []
    for column, value in ((dataset["year"], year), (dataset["district"], district)):
        if column and value is not None:
            conditions.append(f"{column} = ?")
            values.append(value)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    columns = ", ".join(dataset["columns"])

    with connect_readonly(db_path) as con:
        total = con.execute(f"SELECT count(*) FROM {name}{where}", values).fetchone()[0]
        rows = con.execute(
            f"SELECT {columns} FROM {name}{where} ORDER BY {dataset['order']}, rowid "
            f"LIMIT {PAGE_SIZE} OFFSET ?", [*values, (number - 1) * PAGE_SIZE]).fetchall()
    return {
        "columns": list(dataset["columns"].values()),
        "rows": [[to_cell(value) for value in row] for row in rows],
        "total": total,
        "page": number,
        "pages": min(MAX_PAGE, max(1, -(-total // PAGE_SIZE))),
    }
