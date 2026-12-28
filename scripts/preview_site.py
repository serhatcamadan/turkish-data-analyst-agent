"""Look at the page without the API: canned answers, real queries, no cost.

    uv run python -m scripts.preview_site    then open http://127.0.0.1:8001

Type "hata" for a failed answer, "kapsam" for a scope warning, "tarife" for a
long table.
"""

import os
import tempfile
import time
from types import SimpleNamespace

import uvicorn

import api.limits
from api.app import create_app

ANSWERS = [
    ("2035", "not_in_data", None,
     "Veride 2035 yılı ya da geleceğe ait bir tahmin yok. Abone sayıları 2007–2023 yıllarını kapsıyor."),
    ("kapsam", "scope_warning", None,
     "2024 yılında yalnızca Ocak–Eylül verisi var; tam bir yılla doğrudan kıyaslamak yanıltıcı olur."),
    ("hata", "answer", "SELECT yok FROM tuketim", "Bu cevap gösterilmez."),
    ("abonelik", "answer",
     "SELECT abonelik_grubu, sum(toplam_tuketim_m3) AS toplam_tuketim_m3 FROM tuketim "
     "WHERE yil = 2021 AND abonelik_turu = 'Su' AND abonelik_grubu IS NOT NULL "
     "GROUP BY abonelik_grubu ORDER BY toplam_tuketim_m3 DESC",
     "Önizleme cevabı: 2021'de su tüketimi en çok Konut grubunda. Bu uzun cümle, cevabın iki satırı "
     "aştığında nasıl kısaltıldığını ve devamının nasıl açıldığını görmek için yazıldı; "
     "gerçek cevapta sayılar modelden gelir ve tabloyla birlikte gösterilir."),
    ("aylara", "answer",
     "SELECT ay, sum(uretim_m3) AS toplam_uretim_m3 FROM uretim WHERE yil = 2023 GROUP BY ay ORDER BY ay",
     "Önizleme cevabı: 2023'te aylık su üretimi."),
    ("kaç ilçe", "answer", "SELECT count(DISTINCT ilce) AS ilce_sayisi FROM tuketim",
     "Önizleme cevabı: verilerdeki ilçe sayısı."),
    ("tarife", "answer",
     "SELECT abone_tipi, kademe, gecerlilik_tarihi, su_fiyati, atiksu_fiyati FROM tarife LIMIT 60",
     "Önizleme cevabı: tarife satırları."),
]


def create(**request):
    question = request["messages"][0]["content"].lower()
    status, sql, text = next(
        (answer[1:] for answer in ANSWERS if answer[0] in question),
        ("not_in_data", None, "Bu önizleme yalnızca örnek soruları tanır."),
    )
    time.sleep(1.5)  # long enough to see the loading state
    block = SimpleNamespace(type="tool_use", id="preview", name="submit_answer",
                            input={"status": status, "text": text, "sql": sql})
    return SimpleNamespace(content=[block], stop_reason="tool_use",
                           usage=SimpleNamespace(input_tokens=0, output_tokens=0))


def main() -> None:
    # Its own counter file, and no practical limit while looking at the page.
    os.environ["STATE_DIR"] = tempfile.mkdtemp()
    api.limits.PER_ADDRESS = api.limits.PER_DAY = 10_000
    model = SimpleNamespace(messages=SimpleNamespace(create=create))
    uvicorn.run(create_app(model), host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
