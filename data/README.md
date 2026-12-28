# Data

Open water data of İzmir, published by İzmir Metropolitan Municipality / İZSU.
The dataset pages name the
[İzmir Metropolitan Municipality Open Data License](https://acikveri.bizizmir.com/en/license);
the portal footer states
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Downloaded on 2026-12-28. The raw files live in `data/raw/`, are not committed
and are never edited.

| File in `data/raw/` | Content | Source |
|---|---|---|
| `izsu-yillik-ilce-mahalle-su-tuketimi.csv` | Water consumption by district and neighbourhood | [dataset](https://acikveri.bizizmir.com/tr/dataset/yillik-ilce-ve-mahalle-bazli-su-tuketim-miktarlari) |
| `yillik-ilce-abone-sayilari.csv` | Subscriber counts by district | [dataset](https://acikveri.bizizmir.com/en/dataset/yillik-ilce-bazinda-abone-sayilari) |
| `su-atiksu-tarifeleri.csv` | Water and wastewater tariffs | [dataset](https://acikveri.bizizmir.com/en/dataset/yillik-tarife-bilgileri-artislari) |
| `izsu-su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi.csv` | Water production by month and source | [dataset](https://acikveri.bizizmir.com/en/dataset/su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi) |

All files are semicolon separated and UTF-8 encoded with a byte order mark.

## Build the database

Run from the repository root:

```bash
uv run python -m data.build_db   # writes data/su.duckdb
uv run python -m data.check_db   # sanity checks
```

Tables and columns are described in [the data dictionary](../docs/data_dictionary.md).
