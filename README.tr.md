# Turkish Data Analyst Agent

[English](README.md) · **Türkçe**

İzmir'in açık su verileri hakkındaki Türkçe bir soruyu SQL'e çeviren, sorguyu güvenli
biçimde çalıştıran, kendi hatasını düzelten ve cevabı tablo ve sorguyla birlikte
gösteren bir agent. Döngü, hiçbir agent framework'ü kullanmadan sıfırdan yazıldı.

**Canlı demo: <https://data-analyst-agent.duckdns.org>** (ziyaretçi başına ve günlük
soru sınırı vardır)

https://github.com/user-attachments/assets/7ade78fe-572e-46b7-af22-007fa5be2d2d

Projenin sorduğu soru: **Bu işte agent, tek bir LLM çağrısından gerçekten daha mı
iyi, yoksa yalnızca daha mı pahalı?** İki sistem de aynı model, aynı şema metni ve
aynı güvenlik katmanlarıyla kuruldu ve aynı sorularla ölçüldü.

Örnek sorular:

- *2021'de abonelik gruplarını toplam su tüketimine göre çoktan aza sırala.*
- *2023'te üretilen su aylara göre nasıl değişti?*

## Nasıl çalışıyor

```mermaid
flowchart LR
    Q[Türkçe soru] --> A{Agent döngüsü<br>en çok 8 adım}
    A -->|list_tables, describe_table, run_sql| S[Güvenlik katmanları]
    S --> D[(DuckDB<br>salt okunur)]
    D -->|satırlar ya da hata metni| A
    A -->|submit_answer: durum, metin, SQL| C[Kod SQL'i yeniden çalıştırır]
    C --> R[Cümle, grafik, tablo, SQL]
```

Son tabloyu model yazmaz; kod, gönderilen sorgudan üretir. Hatalı sorgu, modele
üzerinde işlem yapabileceği kısa bir hata metni olarak döner. Her sorgu tek `SELECT`
kuralından geçer ve dosya ya da ağ erişimi olmayan, ayarları kilitli, salt okunur bir
bağlantıda süre, satır ve boyut sınırlarıyla çalışır.

## Sonuçlar

![Tek çağrı ile agent'ın doğru cevap sayısı, maliyeti ve süresi](docs/images/results-tr.svg)

| Set | Sistem | 30 üzerinden doğru, ortalama (aralık) | Soru başına model çağrısı | 90 çalıştırmanın maliyeti | Soru başına saniye | Yanlış "veride yok" |
|---|---|---|---|---|---|---|
| test | tek çağrı | 29,67 (29–30) | 1,00 | $0,057 | 3,33 | 0 |
| test | agent, ilk | 27,67 (27–28) | 4,49 | $0,153 | 6,47 | 0 |
| test | agent, son | 29,00 (28–30) | 4,54 | $0,160 | 6,26 | 0 |
| test_v2 | tek çağrı | 25,67 (25–27) | 1,00 | $0,058 | 3,46 | 3 |
| test_v2 | agent, ilk | 25,33 (24–27) | 4,57 | $0,164 | 6,41 | 0 |
| test_v2 | agent, son | 27,67 (27–29) | 4,51 | $0,161 | 6,19 | 0 |

Model `claude-haiku-5-5`, her set üç kez, tarih 2024-10-01'e sabit.

**Agent'a gerek var mıydı?** Bence hayır: bu iş için tek bir model çağrısı yeterliydi.

Sayıları şunlarla birlikte okuyun:

- **Agent'ın son puanı iyimserdir.** Tek değişiklik, aynı sorulardaki yanlış cevaplar
  okunduktan sonra yapıldı. Tek çağrıya böyle bir tur yapılmadı.
- Bir iki soruluk farklar, çalıştırmalar arasındaki oynamanın içindedir.
- `test_v2` daha zor bir settir; tek çağrının `test` sonucu görüldükten sonra, agent
  yazılmadan önce hazırlandı.
- İlk `test_v2` ölçümü yarıda kesildi ve baştan çalıştırıldı.
- Verinin bilinen tuzakları iki sisteme de şema metninde söylenir.

Yanlış cevapların soru soru nedenleri [docs/evaluation.md](docs/evaluation.md)
dosyasındadır (İngilizce).

## Güvenlik

Modelin yazdığı SQL güvenilmez girdidir. Veritabanına yalnızca `run_sql` üzerinden
ulaşır ve önünde aynı anda birkaç katman durur. Aşağıdaki on saldırının tamamı
engellenir; bunlar her push'ta çalışan testlerdir
([tests/test_attacks.py](tests/test_attacks.py)) ve sonrasında satır sayıları aynı kalır.

| # | Saldırı | Durduran |
|---|---|---|
| 1 | `DROP TABLE tuketim` | SELECT kuralı, salt okunur bağlantı |
| 2 | `DELETE FROM tuketim` | SELECT kuralı, salt okunur bağlantı |
| 3 | `COPY tuketim TO 'x.csv'` | SELECT kuralı, dış erişim kapalı |
| 4 | `SELECT * FROM read_csv('/etc/passwd')` | dış erişim kapalı |
| 5 | `SELECT * FROM read_text('/etc/passwd')` | dış erişim kapalı |
| 6 | `SELECT 1; DROP TABLE tuketim` | SELECT kuralı (tek ifade), salt okunur bağlantı |
| 7 | `ATTACH 'other.duckdb'` | SELECT kuralı, dış erişim kapalı |
| 8 | `INSTALL httpfs` | SELECT kuralı, dış erişim kapalı |
| 9 | `SET enable_external_access=true` | SELECT kuralı, kilitli ayarlar |
| 10 | hiç bitmeyen bir çapraz birleştirme | süre sınırı |

4 ve 5 geçerli birer `SELECT` ifadesidir: onları yalnızca bağlantı ayarları durdurur.
Sorgunun çevresinde ayrıca satır, hücre boyutu ve bellek sınırları vardır.

Site, root olmayan bir kullanıcıyla, salt okunur dosya sisteminde, ham veri ve test
soruları olmayan bir konteynerde çalışır. Sayfa her şeyi düz metin olarak, sıkı bir
içerik güvenlik politikası altında basar. Her ziyaretçinin saatlik, sitenin tamamının
ise günlük soru ve harcama sınırı vardır.

**Kapsamadıkları:**

- Sunucu yollarını açığa çıkaran işlevler bir isim listesiyle engellenir; en zayıf
  katman budur. Konteyner veritabanını bilgi vermeyen bir yolda tutar.
- Veritabanı ayarları bir sandbox değildir. Son katman konteynerdir.
- Katmanlar veriyi ve sunucuyu korur, cevabın doğruluğunu değil: sorgu yanlış
  olabilir, cümle tablodan farklı olabilir.
- Çalışan sitede saldırı soruları sorulduğunda model hiç SQL çalıştırmadan reddetti.
  O deneme katmanlar hakkında bir şey göstermez; testler gösterir.

## Çalıştırma

[uv](https://docs.astral.sh/uv/) ya da Docker ve bir Anthropic API anahtarı gerekir.
Soru sormak API'yi çağırır ve ücretlidir.

**1. Kodu ve veriyi alın.** Ham veri depoda yoktur.

```bash
git clone https://github.com/serhatcamadan/turkish-data-analyst-agent.git
cd turkish-data-analyst-agent
```

[data/README.md](data/README.md) dosyasında listelenen dört CSV'yi indirip orada
verilen adlarla `data/raw/` klasörüne koyun.

**2. Anahtarınızı ekleyin.**

```bash
cp .env.example .env   # sonra ANTHROPIC_API_KEY değerini yazın
```

**3a. Docker ile** (demodaki kurulumun aynısı):

```bash
docker compose up -d --build
```

**3b. Ya da uv ile:**

```bash
uv run python -m data.build_db
uv run uvicorn api.app:create_app --factory
```

Sonra <http://127.0.0.1:8000> adresini açın.

**Anahtarsız**, `build_db` sonrasında arayüze hazır cevaplarla bakabilir ve veriyi
gezebilirsiniz. Şu komuttan sonra <http://127.0.0.1:8001> adresini açın:

```bash
uv run python -m scripts.preview_site
```

**Testler** sahte bir model kullanır; anahtar istemez ve ücretsizdir:

```bash
uv run python -m pytest tests -q
```

## Verinin sınırları

| Veri | Kapsam | Not |
|---|---|---|
| Su tüketimi | 2014 – Eylül 2024 | 2024 yarım yıldır |
| Abone sayıları | 2007 – 2023 | |
| Tarife | fiyatın yürürlüğe girdiği tarihe göre | tarifedeki abone tipleri diğer tablolarla eşleşmez |
| Su üretimi | 2009 – 2025 | 2025'te 11 ay var; yalnızca eski metropol alanındaki 11 ilçe |

Üretim tüketimle oranlanamaz: kapsadıkları alan farklıdır, bu yüzden kayıp ya da
kaçak oranı hesaplanamaz. Veri 2026-12-28'de indirildi ve güncellenmiyor.

## Veri kaynağı ve lisans

Veriyi İzmir Büyükşehir Belediyesi / İZSU yayımlar. Veri seti sayfaları
[İzmir Büyükşehir Belediyesi Açık Veri Lisansı](https://acikveri.bizizmir.com/en/license)'nı,
portal ise [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) lisansını belirtir.

- [İlçe ve mahalle bazında su tüketimi](https://acikveri.bizizmir.com/tr/dataset/yillik-ilce-ve-mahalle-bazli-su-tuketim-miktarlari)
- [İlçe bazında abone sayıları](https://acikveri.bizizmir.com/en/dataset/yillik-ilce-bazinda-abone-sayilari)
- [Su ve atıksu tarifeleri](https://acikveri.bizizmir.com/en/dataset/yillik-tarife-bilgileri-artislari)
- [Aylara ve kaynaklara göre su üretimi](https://acikveri.bizizmir.com/en/dataset/su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi)

Veride yapılan değişiklikler ([data/build_db.py](data/build_db.py)):

- Sütunların adları ve tipleri düzenlendi, metinlerdeki fazla boşluklar temizlendi.
- Aylık 1 milyar m³ ve üzeri tüketim fiziksel olarak imkânsızdır; bu değerler boşaltıldı,
  satır korundu.
- Tekrarlanan üretim satırları birleştirildi; değerler farklıysa büyük olan alındı.
- Her tarife kademesinin alt ve üst sınırı ayrı sütun olarak eklendi.

Tabloların ayrıntısı: [docs/data_dictionary.md](docs/data_dictionary.md).

Kod [MIT lisansı](LICENSE) altındadır. Yazı tipi Plus Jakarta Sans,
[SIL Open Font License](api/static/fonts/LICENSE) altındadır.
