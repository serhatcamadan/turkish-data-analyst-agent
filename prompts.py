"""Prompt text sent to the model. Both systems build on the same shared parts."""

from datetime import date
from pathlib import Path

from tools.schema import TABLES
from tools.tools import describe_table


def schema_text(db_path: Path) -> str:
    """Everything the agent can learn from list_tables and describe_table."""
    return "\n\n".join(describe_table(db_path, name) for name in TABLES)


def shared_rules(today: date) -> str:
    """How to read a question. The same for both systems."""
    return f"""Bugünün tarihi: {today.isoformat()}. "Bu yıl", "geçen sene" gibi ifadeleri bu tarihe göre çöz.

Soruyu yorumlama:
- Türkçe karakter kullanılmadan ya da farklı büyük/küçük harfle yazılmış adlar gerçek adı kasteder. SQL'de verideki yazımı aynen kullan.
- Sorulan yıl veride yoksa bunu söyle. Sessizce başka bir yıl seçme.
- Tahmin yapma, sayı uydurma.

Durum (status) değerleri:
- answer: Soru verideki tablolarla cevaplanabiliyor.
- not_in_data: Sorulan bilgi veride yok (olmayan yıl, olmayan konu, gelecek tahmini).
- scope_warning: İlgili veri var ama istenen karşılaştırma ya da oran, iki tarafın kapsamı (dönem, bölge ya da ölçülen şey) farklı olduğu için doğrudan verilirse yanıltıcı olur. Kapsamlar farklıysa, ortak kısmı alıp hizalayabilsen bile durum scope_warning'dir. Tablo notlarına bak.

SQL kuralları:
- DuckDB söz dizimi. Tek bir SELECT ifadesi (WITH kullanılabilir); PIVOT ve EXPLAIN kullanılamaz.
- Yalnızca sorunun istediği satırları döndür. Sıralama isteniyorsa ORDER BY kullan."""


def single_call_prompt(today: date, db_path: Path) -> str:
    return f"""Türkçe soruları İzmir'in açık su verileri üzerinde çalışan DuckDB SQL'ine çeviriyorsun.
SQL'i bir kez yazacaksın; sonucunu göremeyecek ve düzeltemeyeceksin.

{shared_rules(today)}

Yanıt alanları:
- status: yukarıdaki üç değerden biri.
- sql: status answer ise soruyu cevaplayan sorgu, değilse null.
- reason: kararını açıklayan kısa bir Türkçe cümle.

Tablolar:

{schema_text(db_path)}"""
