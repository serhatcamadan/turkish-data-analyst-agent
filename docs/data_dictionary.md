# Veri sözlüğü

İzmir'in açık su verileri (İzmir Büyükşehir Belediyesi / İZSU). Veritabanı: `su.duckdb`.

İlçe adları büyük harfle ve Türkçe karakterlerle yazılıdır (`KARŞIYAKA`, `ALİAĞA`). `ilce` ve `abone_tipi` sütunları tablolarda aynı adı taşır.

## tuketim

1 satır = bir yıl, ay, ilçe, mahalle, abonelik grubu, abonelik türü ve abone tipi için abone adedi ve toplam tüketim.
Kapsam: 2014–2024, 30 ilçe. **2024 yalnızca Ocak–Eylül.**

| Sütun | Tip | Anlam | Örnek |
|---|---|---|---|
| `yil` | INTEGER | Yıl | 2023 |
| `ay` | INTEGER | Ay (1–12) | 7 |
| `ilce` | VARCHAR | İlçe | `ALİAĞA` |
| `mahalle` | VARCHAR | Mahalle | `ATATÜRK` |
| `abonelik_grubu` | VARCHAR | Konut, Konut Dışı, Sanayi, Sulama, Tarım Hayvan; boş olabilir | `Konut` |
| `abonelik_turu` | VARCHAR | `Su` ya da `Atıksu` | `Su` |
| `abone_tipi` | VARCHAR | Ayrıntılı abone tipi | `KONUT` |
| `abone_adedi` | BIGINT | Satırdaki abone sayısı | 2205 |
| `toplam_tuketim_m3` | DOUBLE | Bu abonelerin o aydaki **toplam** tüketimi (m³) | 25623 |

- Su tüketimi için `abonelik_turu = 'Su'` kullanılır. Atıksu satırları su tüketimine eklenmez.
- Kaynakta sütunun adı `ORTALAMA_TUKETIM`; değerler toplam gibi davrandığı için yeniden adlandırıldı. Bu, veriden yapılan bir çıkarımdır.
- Fiziksel olarak imkânsız değerler (10⁹ m³ ve üstü) boş (`NULL`) bırakıldı.
- Atıksu tarafında güvenilmeyecek kadar büyük değerler vardır.

## abone

1 satır = bir yıl, ilçe ve abone tipi için abone sayısının bir parçası.
Kapsam: 2007–2023.

| Sütun | Tip | Anlam | Örnek |
|---|---|---|---|
| `yil` | INTEGER | Yıl | 2014 |
| `ilce` | VARCHAR | İlçe | `ALİAĞA` |
| `abone_tipi` | VARCHAR | Abone tipi | `KONUT` |
| `abone_sayisi` | BIGINT | Parçadaki abone sayısı | 3723 |

- Aynı yıl, ilçe ve tip için birden fazla satır vardır, bazıları birebir aynıdır. **Her zaman `sum(abone_sayisi)` alınır.** Satırların mahalle kırılımı olduğu varsayılmaktadır; kaynak bunu belirtmez.
- Bu sayı `tuketim.abone_adedi` ile karşılaştırılmaz: yıllık toplam, aylık tüketim kaydındaki abone sayısından yaklaşık 1,4–1,8 kat yüksektir.

## tarife

1 satır = bir geçerlilik tarihi, tür, abone tipi ve tüketim kademesi için birim fiyat.

| Sütun | Tip | Anlam | Örnek |
|---|---|---|---|
| `gecerlilik_tarihi` | DATE | Fiyatın geçerli olmaya başladığı tarih | 2024-07-01 |
| `tur` | VARCHAR | `SU`, `ATIK SU` ya da `KÖP` | `ATIK SU` |
| `abone_tipi` | VARCHAR | Tarife abone tipi | `KONUT ABONELERİ` |
| `kademe` | VARCHAR | Tüketim kademesi, kaynaktaki yazımıyla | `4- 10 m3` |
| `kademe_alt_m3` | INTEGER | Kademenin alt sınırı | 4 |
| `kademe_ust_m3` | INTEGER | Üst sınır; "üstü" kademelerinde boş | 10 |
| `su_fiyati` | DOUBLE | Su birim fiyatı (TL/m³ olduğu varsayılır) | 0 |
| `atiksu_fiyati` | DOUBLE | Atıksu birim fiyatı (TL/m³ olduğu varsayılır) | 16.17 |

- Tarifedeki abone tipi adları `tuketim` ve `abone` tablolarındakilerle **aynı değildir**.

## uretim

1 satır = bir yıl, ay ve kaynak için üretilen su.
Kapsam: 2009–2025. **2025'te 11 ay var.**

| Sütun | Tip | Anlam | Örnek |
|---|---|---|---|
| `yil` | INTEGER | Yıl | 2025 |
| `ay` | INTEGER | Ay (1–12) | 11 |
| `kaynak` | VARCHAR | Baraj, kuyu grubu ya da arıtma tesisi | `Tahtalı Barajı` |
| `uretim_m3` | DOUBLE | Üretilen su (m³) | 1622400 |

- İlçe kırılımı yoktur. Üretim yalnızca eski metropol alanındaki 11 ilçeyi kapsar; bu sisteme dışarıdaki bazı ilçelere aktarılan su da girer.
- Tüketimle doğrudan oranlanmaz; kayıp ya da kaçak oranı bu iki tablodan hesaplanamaz.
- Kaynakta yinelenen kayıtlar silindi; değeri farklı 8 ay-kaynak çiftinde büyük olan alındı.
