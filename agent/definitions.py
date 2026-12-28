"""The tools as the model sees them. The model picks a tool from these texts alone."""

from config import STATUSES
from tools.tools import ROWS_SHOWN


def _tool(name: str, description: str, properties: dict) -> dict:
    return {
        "name": name,
        "description": description,
        # strict: the API holds the arguments to the schema.
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    }


TOOL_DEFINITIONS = [
    _tool(
        "list_tables",
        "Veritabanındaki tabloları ve her birinin kısa özetini döndürür. İşe bununla başla.",
        {},
    ),
    _tool(
        "describe_table",
        "Bir tablonun sütunlarını, türlerini, örnek değerlerini ve dikkat notlarını döndürür. "
        "Bir tabloyu sorgulamadan önce bunu çağır.",
        {"table": {"type": "string", "description": "list_tables çıktısındaki tablo adı"}},
    ),
    _tool(
        "run_sql",
        "Tek bir SELECT sorgusunu salt okunur veritabanında çalıştırır. Sütunları, "
        f"ilk {ROWS_SHOWN} satırı ve toplam satır sayısını döndürür; sorgu hatalıysa hata mesajını döndürür.",
        {"sql": {"type": "string", "description": "DuckDB SQL"}},
    ),
    _tool(
        "submit_answer",
        "Son cevabı teslim eder ve işi bitirir. Her soru bu araçla biter.",
        {
            "status": {"type": "string", "enum": list(STATUSES)},
            "text": {
                "type": "string",
                "description": "Kullanıcıya gösterilecek kısa Türkçe cevap. status answer değilse nedenini açıklar.",
            },
            "sql": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "description": "status answer ise sorunun istediği tabloyu döndüren sorgu, değilse null. "
                "Kullanıcının gördüğü sonuç cümlen değil, bu sorgu yeniden çalıştırılarak üretilen tablodur. "
                "Sorunun istediği her ad ve sayı tabloda olmalı; hesabı ve seçimi cümlede değil SQL'de yap; "
                "istenmeyen satır döndürme.",
            },
        },
    ),
]
