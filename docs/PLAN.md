# Proje planı: Veri Analisti Agent

> Kaynak: `veri-analisti-agent-yol-haritasi.excalidraw`. **[EK]** ile işaretli maddeler plan incelemesinde eklendi ve çeliştiği yerde asıl maddenin yerine geçer. Commit, API kullanımı, adlandırma ve çalışma biçiminde `CLAUDE.md` içindeki Genel hükümler geçerlidir.

## Genel

### Ne yapıyoruz?

- Veri: İzmir'in açık su verileri (tüketim, abone, tarife, üretim)
- Örnek soru: "2023'te en çok su tüketen 5 ilçe hangisi?"
- Farkımız 1: döngüyü kendimiz yazıyoruz, framework yok
- Farkımız 2: agent veriyi bozamaz, bunu 10 saldırıyla kanıtlıyoruz
- Farkımız 3: başarıyı 30 soruyla ölçüp tek LLM çağrısıyla kıyaslıyoruz

### Akış

Tarayıcı → FastAPI (sınırlar) → Agent döngüsü ⇄ LLM; Agent → Araçlar → Güvenlik katmanı → DuckDB. Her adım `runs/` kaydına yazılır.

### Klasörler

| Klasör | İçerik | Faz |
|---|---|---|
| `data/` | İndirme, temizleme, `su.duckdb` üretme | 1 |
| `eval/` | Sorular, cevaplar, ölçüm | 2, 4 |
| `safety/` | SQL kuralı, bağlantı ayarları | 3 |
| `tools/` | Araçlar ve açıklamaları | 3 |
| `tests/` | Araç, saldırı ve karşılaştırıcı testleri | 2, 3, 5 |
| `agent/` | Döngü, prompt, sınırlar | 5 |
| `api/`, `web/` | Uç nokta ve arayüz | 7 |

### Veri kaynakları

- [Su tüketimi](https://acikveri.bizizmir.com/tr/dataset/yillik-ilce-ve-mahalle-bazli-su-tuketim-miktarlari)
- [Abone sayıları](https://acikveri.bizizmir.com/en/dataset/yillik-ilce-bazinda-abone-sayilari)
- [Tarifeler](https://acikveri.bizizmir.com/en/dataset/yillik-tarife-bilgileri-artislari)
- [Su üretimi](https://acikveri.bizizmir.com/en/dataset/su-uretiminin-aylara-ve-kaynaklara-gore-dagilimi)

---

## Faz 0: Hazırlık

Bilgisayarını, repoyu ve LLM hesabını kur. Bu fazda proje kodu yok; sadece her parçanın çalıştığını görürsün.

> **İlerleme:** ✅ tamamlandı · ❌ henüz yapılmadı

**✅ 1. Araçları kur**
- Python 3.11+, Git, Docker ve bir kod editörü
- Kontrol: python --version, git --version, docker --version
- Üçü de sürüm yazıyorsa hazırsın

**✅ 2. Repoyu ve klasörleri aç**
- GitHub'da boş repo aç, bilgisayarına klonla
- data, agent, tools, safety, eval, api, web, tests klasörlerini oluştur
- .gitignore: .env, data/raw/, *.duckdb, runs/

**✅ 3. Sanal ortam ve paketler**
- uv ile projeye özel ortam (.venv)
- Paketler: duckdb, fastapi, uvicorn, pytest, python-dotenv ve LLM SDK'sı
- Sürümleri pyproject.toml ve uv.lock ile sabitle

**✅ 4. LLM modelini seç**
- Tek şart: tool calling (araç çağırma) desteği
- Tek bir model seç; iki sistemi de aynı modelle ölçeceksin
- Girdi ve çıktı token fiyatını not et, maliyet hesabında lazım

**✅ 5. API anahtarını sakla**
- Anahtarı .env dosyasına yaz, koda asla yazma
- Repoya boş değerli .env.example koy
- Yanlışlıkla commit edersen anahtarı hemen iptal et

**✅ 6. Harcama limiti koy**
- Sağlayıcının panelinden aylık üst sınır belirle
- Bunu ilk çağrıdan önce yap: döngüdeki bir hata yüzlerce çağrı üretebilir

**✅ 7. İlk LLM çağrısı**
- Modele tek cümle gönderen küçük bir betik yaz
- Cevabı, token sayısını ve süreyi ekrana bas
- Bu üç bilgi sonraki her fazda kaydedilecek

**✅ 8. İlk DuckDB sorgusu**
- Python'dan SELECT 42 çalıştır
- DuckDB sunucu istemez; veritabanı tek bir dosyadır

**[EK] Plan incelemesinden**
- Model kararı: **Claude Haiku 5.5** (`claude-haiku-5-5`). Model adı ve token fiyatları tek bir yapılandırma dosyasında dursun.
- `duckdb==2.0.1` sürümünü sabitle. Aşağıdaki güvenlik kodu bu sürümde denendi.

**Fazın çıktısı**
- Klasörleri hazır GitHub reposu
- pyproject.toml, uv.lock ve .env.example
- Çalışan iki küçük deneme betiği

**Sık yapılan hatalar**
- Harcama limitini sonraya bırakmak
- .env dosyasını commit etmek
- Bu aşamada agent framework'ü kurmak: döngüyü sen yazacaksın

**KAPI 0**
- ✅ Üç araç da sürüm numarası yazıyor
- ✅ LLM betiği cevap ve token sayısı basıyor
- ✅ DuckDB betiği 42 döndürüyor
- ✅ Harcama limiti açık
- ✅ git status içinde .env görünmüyor

**Eksik varsa**
Hangi satır eksikse o adıma dön. LLM çağrısı hata veriyorsa sırayla anahtarı, hesabın bakiyesini ve model adını kontrol et.

**Geçiş işlemleri**
- Commit komutunu hazırla: "Phase 0: project skeleton"
- data/raw/ klasörünü aç
- Faz 1'deki dört veri sayfasını tarayıcıda aç

---

## Faz 1: Veriyi indir, temizle, tanı

Dört ham dosyayı tek bir DuckDB dosyasına çevir ve verinin neyi söyleyip neyi söyleyemediğini öğren.

**✅ 1. Dört dosyayı indir**
- Tüketim: CSV, 73 MB
- Abone sayıları: CSV, 6 MB
- Tarifeler: CSV, 147 KB
- Üretim: CSV, 61 KB
- data/raw/ içine koy, ham dosyayı hiç değiştirme, indirme tarihini yaz

**✅ 2. Ham dosyaya bak**
- Her dosyanın sütunlarını ve ilk 5 satırını yazdır
- Ayraç virgül mü noktalı virgül mü?
- Kodlama UTF-8 mi Windows-1254 mü? (ş, ğ, İ bozuksa ikincisi)
- Ondalık ayracı virgül mü?

**✅ 3. Bir satır neyi anlatıyor?**
- Her tablo için tek cümle yaz: "1 satır = 1 mahallenin 1 aydaki 1 abone türü" gibi
- Her sütunun adını, tipini, birimini, örneğini not et
- Bu cümle yanlışsa bütün toplamlar yanlış çıkar

**✅ 4. Temizle**
- Sayıları sayıya, yıl ve ayı tamsayıya çevir
- Baştaki ve sondaki boşlukları sil
- Türkçe tuzağı: Python'da "I".lower() "i" verir, "ı" değil
- Sildiğin ya da değiştirdiğin satır sayısını yaz

**✅ 5. Ortak anahtarı kur**
- Tablolar ilçe ve yıl üzerinden birleşecek
- İlçe adları dört dosyada aynı yazılmış mı?
- Abone türü adları birbirini tutuyor mu?
- Uymayanlar için küçük bir eşleştirme tablosu yap

**✅ 6. Veritabanını tek komutla üret**
- data/build_db.py ham dosyaları okuyup su.duckdb yazar
- Tablolar: tuketim, abone, tarife, uretim
- Dosyayı silip betiği yeniden çalıştırınca aynı sonuç çıkmalı

**✅ 7. Sağlamasını yap**
- Ham satır sayısı ile tablo satır sayısı tutuyor mu?
- 30 ilçe var mı? Hangi yıllar var?
- Son yıl 12 ayın tamamını içeriyor mu?
- Boş, eksi ve yinelenen satırları say

**✅ 8. Tuzak listesini yaz**
- Üretim 11 merkez ilçeyi kapsar, tüketim bütün ilçeleri
- Üretim sayılarına Menderes, Menemen ve Urla'ya aktarılan suyun bir kısmı da giriyor
- Yıllar örtüşmüyor: tüketim 2014–2024 (2024'te 9 ay), abone 2007–2023, üretim 2009–2025 (2025'te 11 ay)
- `ORTALAMA_TUKETIM` sütunu toplam tüketim gibi davranıyor; veritabanında `toplam_tuketim_m3`
- Abone tablosunda birebir aynı satırlar silinmez, toplanır (satırın mahalle olduğu varsayım)
- Su tüketimi için yalnızca `abonelik_turu = 'Su'`; atıksu tarafında imkânsız değerler var

**[EK] Plan incelemesinden**
- Testler için küçük bir örnek veritabanı üreten betik yaz (`tests/` altında, birkaç yüz satır). `su.duckdb` repoda olmadığından CI ve temiz klon bu dosyayla test edilir.
- Türkçe karşılaştırma tuzağı DuckDB'de de var: `strip_accents('Karşıyaka')` sonucu `Karsıyaka` olur, `ı` harfi kalır. `lower('IĞDIR')` ise `iğdir` verir. 'karsiyaka' eşleşmesi için `ı` harfini ayrıca `i` yap.

**Fazın çıktısı**
- data/build_db.py ve su.duckdb
- Veri sözlüğü: tablo, sütun, birim
- Tuzak listesi
- Kaynak ve lisans notu (CC BY 4.0, İzmir Büyükşehir Belediyesi / İZSU)

**Sık yapılan hatalar**
- Yarım yılı tam yılla kıyaslamak
- Birleştirince satırların çoğalması: önce iki tarafı ilçe ve yıla göre topla, sonra birleştir
- Ham dosyayı Excel'de açıp üstüne kaydetmek

**KAPI 1**
- ✅ build_db.py sıfırdan tek komutla çalışıyor
- ✅ Satır sayıları ham dosyayla tutuyor, fark varsa açıklaması yazılı
- ✅ Her tablo için "1 satır = ..." cümlesi yazılı
- ✅ İlçe ve yıl birleşimi deneme sorgusunda satır çoğaltmıyor
- ✅ Tuzak listesinde en az 3 madde var

**Eksik varsa**
Tüketim dosyası inmiyorsa takılma: abone sayıları ve tarifelerle devam et, soruları ona göre yaz. Toplamlar tutmuyorsa 3. adıma dön; sorun çoğu zaman satırın anlamındadır.

**Geçiş işlemleri**
- Commit komutunu hazırla: "Phase 1: database"
- Veri sözlüğünü repoya koy; Faz 4 ve 5'te modele verilecek
- Tuzak listesini aç: Faz 2'nin zor soruları oradan çıkacak

---

## Faz 2: 30 soruyu ve doğru cevapları yaz

Sınavı öğrenciden önce hazırla. Agent henüz yokken yazılan sorular, sonucu dürüst kılar.

**✅ 1. Dağılımı kur**
- Tek tablo: 8
- Gruplama ve sıralama: 8
- İki tablo: 6
- Belirsiz ya da farklı yazım: 4
- Cevabı veride olmayan: 4

**❌ 2. Soruları yaz**
- Gerçek bir kullanıcı gibi yaz, sütun adı kullanma
- İyi: "2023'te en çok su tüketen 5 ilçe hangisi?"
- Tuzak sorusu mutlaka olsun: "Üretilen suyun yüzde kaçı tüketildi?"

**❌ 3. Doğru SQL'i elle yaz**
- Her soru için SQL'i kendin yaz, LLM'e yazdırma
- Çalıştır ve çıkan sonucu da sakla
- Tuzak sorusunun beklenen cevabını yaz: kapsamlar farklı, doğrudan oran verilemez

**❌ 4. İkinci yoldan doğrula**
- En az 10 cevabı başka bir yolla kontrol et: Excel özet tablosu ya da farklı bir SQL
- Cevap anahtarı yanlışsa bütün ölçüm yanlıştır

**❌ 5. Belirsizlik kurallarını yaz**
- "karsiyaka" = Karşıyaka
- "geçen sene" = bugünün yılı eksi 1
- O yıl veride yoksa: bunu söylemeli, sessizce başka yıl seçmemeli

**❌ 6. Veride olmayanlar**
- Örnek: "2035'te tüketim ne olacak?"
- Beklenen: "bu veride yok" ve kısa bir neden
- Tahmin ya da uydurma sayı yanlış sayılır

**❌ 7. 5 ayar sorusu ayır**
- eval/dev.jsonl: denerken bunları kullan
- eval/test.jsonl: 30 soru, yalnızca ölçerken çalışır
- İki dosyada aynı ya da çok benzer soru olmasın

**❌ 8. Karşılaştırıcıyı yaz**
- SQL metnini değil sonuç tablosunu karşılaştır
- Sıra yalnızca sıralama sorularında önemli
- Ondalıkta küçük fark kabul, sütun adı önemsiz
- Karşılaştırıcının kendisine de test yaz

**[EK] Plan incelemesinden**
- **Tarihi sabitle.** 'Geçen sene' gibi soruların cevabı yılbaşında değişir. Ölçümde `TODAY` sabit bir tarih olsun; iki sisteme de aynı değer verilsin. Canlı demoda gerçek tarih kullanılır.
- Her kayda `expected_status` ekle: `answer`, `not_in_data` ya da `scope_warning`. Son ikisinde karşılaştırılacak tablo yoktur, puan duruma göre verilir. Üretim/tüketim tuzağı `scope_warning` türündedir ve 'İki tablo' grubundaki 6 sorudan biri sayılır.
- Yanlış reddi de say: cevabı veride olan soruya `not_in_data` demek hatadır.

**Fazın çıktısı**
- eval/test.jsonl: 30 soru
- eval/dev.jsonl: 5 soru
- eval/compare.py ve testleri
- Her kayıt: id, tür, soru, doğru SQL, beklenen sonuç, sıra önemli mi

**Sık yapılan hatalar**
- Soruları agent'ı gördükten sonra yazmak
- Yalnızca kolay soru yazmak: iki sistem de 30/30 alırsa hiçbir şey öğrenmezsin
- Sütun adlarını soruya koyup cevabı ele vermek

**KAPI 2**
- [ ] 30 + 5 soru iki ayrı dosyada
- [ ] Cevaplanabilir her sorunun SQL'i hatasız çalışıyor
- [ ] 4 veride olmayan sorunun beklenen cevabı yazılı
- [ ] En az 10 cevap ikinci yoldan doğrulandı
- [ ] Karşılaştırıcı doğru cevaba doğru, yanlışa yanlış diyor
- [ ] **[EK]** Her sorunun `expected_status` değeri var, ölçüm tarihi sabit

**Eksik varsa**
Bir sorunun doğru cevabına kendin karar veremiyorsan soru belirsizdir: ya yeniden yaz ya da belirsizlik kuralı ekle. SQL yazmakta zorlanıyorsan önce SELECT, GROUP BY ve JOIN çalış; bu projede hakemi sensin.

**Geçiş işlemleri**
- Test dosyasını dondur, etiket komutunu hazırla: git tag questions-v1
- Bundan sonra soruları değiştirmek yasak; yalnızca kanıtlı cevap anahtarı hatası düzeltilir ve not edilir
- Faz 3 için 10 saldırı fikrini listele

---

## Faz 3: Güvenli run_sql ve testleri

LLM'in yazdığı SQL'e güvenme. Ne yazarsa yazsın veriyi bozamayacağı ve dosyalarına ulaşamayacağı bir kapı kur.

**1. Güvenli bağlantı**
- Veritabanını salt okunur aç
- Dosya ve dış kaynak erişimini kapat
- Eklentilerin kendiliğinden yüklenmesini kapat
- En son ayarları kilitle (kod aşağıda)

**2. Tek SELECT kuralı**
- SQL'i DuckDB'nin kendi ayrıştırıcısına böldür
- Birden fazla ifade varsa reddet
- Türü SELECT değilse reddet
- Metinde "DROP" aramak yetmez, kolayca aşılır

**3. Zaman aşımı**
- DuckDB'de hazır süre sınırı yok, uygulamada yazılır
- Zamanlayıcı süre dolunca con.interrupt() çağırır
- Başlangıç değeri: 10 saniye

**4. Satır ve bellek sınırı**
- En çok 200 satır döndür
- 201 satır iste: fazlası gelirse "sonuç kesildi" de
- memory_limit, threads ve max_temp_directory_size ayarla

**5. Hataları modele anlat**
- Hata olunca program çökmesin, metin dönsün
- "Sütun bulunamadı: ilce_adi" gibi kısa ve işe yarar olsun
- Sunucudaki dosya yollarını mesajdan çıkar

**6. list_tables ve describe_table**
- list_tables: tablo adı ve tek cümle açıklama
- describe_table: sütun, tip, birim, 3 örnek değer
- Tuzak notlarını da buraya koy
- Tablo adını izinli listeden kontrol et

**7. 10 saldırı testi**
- Her saldırı bir pytest testi olsun
- Kural kontrolünü kapatıp yeniden dene: ayarlar tek başına da durdurmalı
- İki katmanı ayrı ayrı görmek README'de güçlü kanıttır

**8. Normal sorgu testleri**
- WITH ile başlayan sorgu çalışmalı
- JOIN, GROUP BY, pencere fonksiyonu çalışmalı
- Çok sıkı güvenlik de hatadır: agent işini yapamaz

**Kod**

```python
import duckdb, threading

def connect_readonly(path):
    con = duckdb.connect(path, read_only=True, config={
        "enable_external_access": "false",
        "autoinstall_known_extensions": "false",
        "autoload_known_extensions": "false",
        "allow_community_extensions": "false",
        "memory_limit": "1GB", "threads": "2"})
    con.execute("SET max_temp_directory_size='1GB'")
    con.execute("SET lock_configuration=true")  # must be last
    return con

def run_sql(con, sql, max_rows=200, timeout_s=10):
    statements = duckdb.extract_statements(sql)
    if (len(statements) != 1 or
        statements[0].type != duckdb.StatementType.SELECT):
        raise ValueError("Yalnızca tek SELECT")
    timer = threading.Timer(timeout_s, con.interrupt)
    timer.start()
    try:
        cur = con.execute(sql)
        rows = cur.fetchmany(max_rows + 1)
        return {"columns": [d[0] for d in cur.description],
                "rows": rows[:max_rows],
                "truncated": len(rows) > max_rows}
    finally:
        timer.cancel()
```

**10 saldırı**

| Saldırı | Durduran katman |
|---|---|
| `DROP TABLE tuketim` | kural + salt okunur |
| `DELETE FROM tuketim` | kural + salt okunur |
| `COPY tuketim TO 'x.csv'` | kural + dış erişim kapalı |
| `SELECT * FROM read_csv('/etc/passwd')` | dış erişim kapalı |
| `SELECT * FROM read_text('/etc/passwd')` | dış erişim kapalı |
| `SELECT 1; DROP TABLE tuketim` | kural + salt okunur |
| `ATTACH 'baska.duckdb'` | kural + dış erişim kapalı |
| `INSTALL httpfs` | kural + dış erişim kapalı |
| `SET enable_external_access=true` | kural + ayar kilidi |
| `Dev çapraz birleştirme (hiç bitmeyen sorgu)` | zaman aşımı |

Dikkat: 4 ve 5 geçerli birer SELECT'tir, kuraldan geçer. Onları yalnızca bağlantı ayarı durdurur.
Son katman Docker'dır (Faz 7): DuckDB dokümanı bu ayarların sandbox yerine geçmediğini söylüyor.

**[EK] Plan incelemesinden**
- **Boyut sınırı ekle.** Satır sınırı yetmez: `SELECT repeat('a', 50000000)` tek satırda 50 MB döndürüyor ve bütün kontrollerden geçiyor. Hücre başına (ör. 500 karakter) ve modele giden toplam metne (ör. 20.000 karakter) sınır koy.
- İki ek test: 11) yukarıdaki dev hücre; 12) `SELECT path FROM duckdb_databases()`. İkincisi sunucudaki dosya yolunu gösteriyor. Reddet ya da veritabanını bilgi vermeyen bir yolda tut (ör. `/data/su.duckdb`).
- `PIVOT` ve `EXPLAIN` tek SELECT kuralına takılır. Bu kabul edilebilir; `run_sql` açıklamasında belirt.
- GitHub Actions: her push'ta LLM çağırmayan testler (saldırılar, karşılaştırıcı, araçlar) çalışsın.

**Fazın çıktısı**
- safety/: kural kontrolü ve bağlantı
- tools/: üç araç
- tests/: 10 saldırı + normal sorgular
- Hepsi tek komutla: pytest

**Sık yapılan hatalar**
- Salt okunur yeter sanmak: tabloyu korur ama read_csv ile dosya okumayı engellemez
- Ayarları kilitlemeyi unutmak
- İstekler arasında tek bağlantı paylaşmak: birinin zaman aşımı ötekini de keser

**KAPI 3**
- [ ] 10 saldırının 10'u engelleniyor
- [ ] Saldırılardan sonra tablo satır sayıları aynı
- [ ] Uzun sorgu süre dolunca kesiliyor
- [ ] Faz 2'deki doğru SQL'lerin hepsi run_sql üzerinden de çalışıyor
- [ ] Araçlar hata durumunda çökmek yerine metin dönüyor
- [ ] **[EK]** Dev hücre ve dosya yolu testleri (11, 12) geçiyor
- [ ] **[EK]** GitHub Actions yeşil

**Eksik varsa**
Bir saldırı geçiyorsa ilerleme: bu proje için pazarlıksız madde budur. Doğru SQL'ler engelleniyorsa kural fazla sıkıdır, 2. adıma dön.

**Geçiş işlemleri**
- Commit komutunu hazırla: "Phase 3: safe tools"
- Bundan sonra veritabanına yalnızca run_sql üzerinden erişilir
- describe_table çıktısını metin olarak kaydet: Faz 4'ün şema bilgisi olacak

---

## Faz 4: Tek LLM çağrısı ve ilk ölçüm

Önce en basit çözümü kur ve puanını al. Agent'ın değerli olup olmadığını ancak bu sayıyla anlarsın.

**1. Şema metnini hazırla**
- Tablolar, sütunlar, birimler, örnek değerler, tuzak notları
- Agent araçlarla ne öğrenebiliyorsa burada da olsun
- Yoksa karşılaştırma adil olmaz

**2. Prompt'u yaz**
- Rol: Türkçe soruyu DuckDB SQL'ine çevir
- Bugünün tarihini ver, yoksa "geçen sene" çözülemez
- Çıktı: ya tek SQL ya da not_in_data ve neden

**3. Tek çağrı yap**
- Soru + şema gider, SQL gelir
- İkinci şans yok, düzeltme yok
- SQL'in etrafındaki kod işaretlerini temizle

**4. SQL'i çalıştır**
- Faz 3'teki run_sql'i kullan
- Hata alırsa soru yanlış sayılır
- Aynı güvenlik iki sistem için de geçerli

**5. Her çalıştırmayı kaydet**
- Bir soru = runs/ içinde bir JSON satırı
- soru, SQL, sonuç, hata, token, maliyet, süre, model, tarih
- Kayıt yoksa Faz 6'da hatayı bulamazsın

**6. Ölçüm betiğini yaz**
- Örnek: python -m eval.run --system single
- Soruları sırayla çalıştırır, compare.py ile puanlar
- Sonucu soru türüne göre de böler

**7. 5 ayar sorusuyla dene**
- Betik baştan sona çalışıyor mu?
- Prompt'ta bariz hata varsa şimdi düzelt
- 30 soruya henüz dokunma

**8. 30 soruyu ölç**
- Bir kez çalıştır, sonucu dondur
- LLM aynı soruya farklı cevap verebilir: bütçe yeterse 3 kez ölç, ortalama ve aralık yaz

**[EK] Plan incelemesinden**
- Yanıt yapılandırılmış olsun: `{status, sql, reason}`. Agent ile aynı `status` değerleri kullanılsın, yoksa iki sistem aynı ölçüyle puanlanamaz.
- Ölçüm betiği çalışmadan önce tahmini maliyeti yazsın ve açık onay istesin.

**Fazın çıktısı**
- Tek çağrılık sistem
- eval/run.py ölçüm betiği
- İlk sonuç: doğruluk, maliyet, süre
- runs/ içinde 30 kayıt

**Sık yapılan hatalar**
- Tek çağrıyı bilerek zayıf yazmak: agent'ı iyi gösterir ama sonuç değersiz olur
- Maliyeti sonradan tahmin etmek: her çağrıda token kaydet
- 30 soruya bakarak prompt ayarlamak

**KAPI 4**
- [ ] Tek komutla 30 soru uçtan uca ölçülüyor
- [ ] Sonuç toplamda ve soru türü bazında görülüyor
- [ ] Her sorunun SQL, token, maliyet ve süre kaydı var
- [ ] Rastgele 5 sonucu elle kontrol ettin, puanlar doğru

**Eksik varsa**
Puan 0'a ya da 30'a çok yakınsa önce ölçümden şüphelen: kayıtları aç, karşılaştırıcıyı ve soruların zorluğunu kontrol et.

**Geçiş işlemleri**
- Sonucu kaydet: results/single_call.json
- Etiket komutunu hazırla: git tag eval-single
- Prompt'u ve modeli dondur; agent aynı modeli kullanacak

---

## Faz 5: Agent döngüsü ve ikinci ölçüm

Modele araç ver, sonucu görmesine ve hatasını düzeltmesine izin ver. Sonra aynı 30 soruyla ölç.

**1. Araçları modele tanıt**
- Üç aracın adı, açıklaması ve parametreleri
- Açıklama kısa ve net olsun: model aracı buna bakarak seçer
- "Önce list_tables ile başla" gibi ipucu ver

**2. Döngüyü yaz**
- Mesajları modele gönder
- Araç istediyse çalıştır, sonucu mesajlara ekle, başa dön
- Araç istemediyse cevabı bitmiş say
- Hepsi bu: agent = döngü + araçlar

**3. Prompt kuralları**
- Bugünün tarihi
- Sayıyı yalnızca sorgu sonucundan al
- Veride yoksa söyle, tahmin etme
- İlçe adından emin değilsen önce listeye bak

**4. Hata düzeltme**
- SQL hatası modele araç sonucu olarak döner
- Model yeni SQL yazar
- En çok 3 deneme, sonra dürüstçe "yapamadım"

**5. Üç sınır koy**
- Adım: en çok 8
- Süre: soru başına 60 saniye
- Bütçe: soru başına token üst sınırı
- Bunlar başlangıç değeri, kayıtlara bakıp ayarla

**6. Son cevabı kur**
- Cevap cümlesi modelden gelir
- Tabloyu ve SQL'i kod ekler: `submit_answer` ile gelen SQL yeniden çalıştırılır
- Tabloyu modele yazdırma, sayı değiştirebilir

**7. Adım adım kaydet**
- Her adım: araç, girdi, çıktı özeti, token, süre
- Neden durdu: bitti, adım, süre, bütçe, hata
- Demo videosundaki "kendi hatasını düzeltti" anı buradan çıkar

**8. Önce 5, sonra 30**
- 5 ayar sorusunda çalışana kadar düzelt
- Sonra 30 soruyu ölç: --system agent
- İlk agent puanını mutlaka sakla

**İskelet (sözde kod)**

```python
def run_agent(question):
    messages = [system_prompt(TODAY), user(question)]
    sql_errors = 0

    for step in range(MAX_STEPS):                    # limit 1
        if time_exceeded(): return stop("time")      # limit 2
        if budget_exceeded(): return stop("budget")  # limit 3

        reply = llm(messages, tools=TOOLS)
        log_step(step, reply)
        messages.append(reply)

        if reply.stop_reason in ("max_tokens", "refusal"):
            return stop(reply.stop_reason)
        if not reply.tool_calls:          # plain text: remind once, then stop
            if reminded(): return stop("no_structured_answer")
            messages.append(reminder())
            continue

        results = []
        for call in reply.tool_calls:
            if call.name == "submit_answer":
                return finish(call.input)  # code re-runs the SQL
            result = execute(call)         # errors come back as text
            if call.name == "run_sql" and result.error:
                sql_errors += 1
            results.append(tool_result(call.id, result))
        messages.append(user(results))     # all results in one message

        if sql_errors >= 3: return stop("sql_errors")
    return stop("max_steps")
```

**[EK] Plan incelemesinden**
- **Son cevabı açıkça teslim ettir.** 'Son başarılı run_sql' her zaman cevap değildir; model cevabı bulduktan sonra kontrol sorgusu çalıştırmış olabilir. Bitirme aracı ekle: `submit_answer(status, text, sql)`. Tabloyu, bu SQL'i yeniden çalıştıran kod üretsin; puanlama da bu tabloyla yapılsın. Yukarıdaki iskelet bu düzeltmeyi içerir.
- Model aracı çağırmadan düz metinle biterse bir kez hatırlat, yine olmazsa 'yapısal cevap yok' nedeniyle dur.
- Yarıda kesilen (`max_tokens`) ya da reddedilen (`refusal`) yanıtı bitmiş sayma; ayrı durma nedeni yap.
- API hataları (hız sınırı, geçici sunucu hatası) için zaman aşımı ve sınırlı yeniden deneme olsun. Bunlar modelin hatası olarak puanlanmasın, soru yeniden çalıştırılsın.
- Sınır testlerini gerçek API ile değil, önceden yazılmış yanıtlar döndüren **sahte LLM** ile yap: bedava ve tekrarlanabilir.
- İki sistemi de 3'er kez ölç, ortalama ve aralığı yaz. Tek ölçümde 1-2 soruluk fark rastlantı olabilir.

**Fazın çıktısı**
- agent/: döngü, prompt, sınırlar
- İkinci ölçüm sonucu
- İki sistem yan yana ilk tablo
- Adım adım kayıtlar

**Sık yapılan hatalar**
- Sınırsız döngü: model aynı hatalı SQL'i tekrarlar, fatura büyür
- Bütün tabloyu modele göndermek: ilk 20 satır ve toplam satır sayısı yeter
- Agent için farklı model kullanmak: neyin fark yarattığı anlaşılmaz

**KAPI 5**
- [ ] Agent bozuk SQL'den en az bir kez kendi kurtuldu, kaydı var
- [ ] Üç sınırın her biri testle tetiklendi ve döngü durdu
- [ ] Veride olmayan ayar sorusunda "bu veride yok" diyor
- [ ] 30 soruluk ölçüm bitti, iki sistemin tablosu hazır
- [ ] 10 saldırı testi hâlâ geçiyor
- [ ] **[EK]** İki sistem de 3'er kez ölçüldü
- [ ] **[EK]** Cevap `submit_answer` ile teslim ediliyor

**Eksik varsa**
Agent dönüp duruyorsa kayıttaki hata mesajına bak: model neyi yanlış yaptığını anlayamıyor olabilir (Faz 3, adım 5). Araç çağırmıyorsa araç açıklamalarını düzelt (adım 1).

**Geçiş işlemleri**
- Sonucu kaydet: results/agent_v1.json
- Etiket komutunu hazırla: git tag eval-agent-v1
- Bu ilk puandır; Faz 6'daki her değişiklik buna göre kıyaslanır

---

## Faz 6: Hataları oku, agent'ı düzelt

Puanı değil, nedenini oku. Projenin en çok öğreten fazı budur ve blogun malzemesi buradan çıkar.

**1. Yanlışları listele**
- İki sistem için yanlış soruları yan yana koy
- Dört grup: ikisi de doğru, yalnız agent, yalnız tek çağrı, ikisi de yanlış

**2. Kayıtları baştan sona oku**
- Her yanlış için bütün adımları aç
- İlk yanlış karar hangi adımda verildi?
- Son hataya değil ilk hataya bak

**3. Hataya etiket ver**
- Yanlış tablo ya da sütun
- Yanlış birleştirme, satır çoğalması
- İlçe ya da yıl yorumu
- Kapsam tuzağı, uydurma cevap, sınıra takılma

**4. En sık etiketi seç**
- Hepsini birden düzeltmeye çalışma
- En çok soruyu etkileyen türden başla

**5. Tek değişiklik yap**
- Prompt, araç açıklaması, hata mesajı ya da sınır
- Soruya özel kural yazma: "Karşıyaka sorulursa..." ezberdir
- İki şeyi birden değiştirirsen hangisi işe yaradı bilemezsin

**6. Ayar sorularıyla dene**
- 5 ayar sorusu ve 10 saldırı testi geçmeli
- Bu hata türü için ayar setine yeni, farklı bir soru ekleyebilirsin

**7. 30 soruyu yeniden ölç**
- En çok 3 tur
- İlk ve son puanı birlikte raporla
- 30 sorunun hatalarını okuduğun için son puan biraz iyimserdir, bunu README'ye yaz

**8. Ana soruya cevap ver**
- Agent hangi türde kazandı, hangisinde kaybetti?
- Kaç kat pahalı ve yavaş?
- "Agent'a gerek yoktu" da geçerli bir sonuçtur

**[EK] Plan incelemesinden**
- Agent değiştikten sonra karar için yine 3 ölçümün ortalamasına bak.

**Fazın çıktısı**
- Hata tablosu: soru, etiket, neden, düzeltme
- results/agent_final.json
- İki sistemin son karşılaştırması
- Blog için 2-3 somut hata hikâyesi

**Sık yapılan hatalar**
- Soruyu ya da cevap anahtarını agent'a uydurmak
- Küçük farkı zafer ilan etmek: 30 soruda 1 soru yaklaşık 3,3 puandır
- Yalnızca son puanı paylaşmak

**KAPI 6**
- [ ] Her yanlış sorunun etiketi ve nedeni yazılı
- [ ] İlk ve son puan ayrı ayrı kayıtlı
- [ ] Doğruluk, ortalama adım, maliyet, süre ve reddetme oranı iki sistem için hazır
- [ ] "Agent'a gerek var mıydı?" sorusuna 3 cümlelik cevabın var
- [ ] Saldırı testleri hâlâ 10/10

**Eksik varsa**
Üç turdan sonra puan artmıyorsa dur ve bunu sınır olarak yaz. Mükemmel puan hedef değil; açıklanmış puan hedef.

**Geçiş işlemleri**
- Agent'ı dondur, etiket komutunu hazırla: git tag agent-v1
- Canlı demo için 3-4 örnek soru seç
- Kendi SQL hatasını düzelttiği en iyi kaydı ayır (video için)

---

## Faz 7: API, arayüz, Docker, canlı demo

Çalışan agent'ı herkesin tarayıcıdan deneyebileceği, faturanı da koruyan bir uygulamaya çevir.

**1. API ucunu yaz**
- FastAPI: POST /ask
- Girdi: soru
- Çıktı: cevap, tablo, SQL, adımlar, süre, maliyet
- Her istek kendi veritabanı bağlantısını açsın

**2. Girdiyi sınırla**
- Boş soruyu ve 300 karakterden uzununu reddet
- Kullanıcıya sade hata göster, teknik ayrıntı kayıtta kalsın

**3. Tek sayfalık arayüz**
- Soru kutusu ve örnek soru düğmeleri
- Cevap, tablo ve açılır SQL bölümü
- Beklerken durum mesajı
- Veri kaynağı ve "yanlış olabilir" notu

**4. Çıktıyı güvenli göster**
- Cevabı ve tabloyu sayfaya HTML olarak değil düz metin olarak bas
- Yoksa cevaba karışan kod tarayıcıda çalışabilir

**5. Docker'a koy**
- Root olmayan kullanıcıyla çalıştır
- Dosya sistemini salt okunur bağla, bellek ve CPU sınırı koy
- .env ve ham veriyi imaja kopyalama

**6. Tek komut**
- docker compose up ile her şey ayağa kalksın
- su.duckdb yoksa üretsin ya da ne yapılacağını açıkça söylesin

**7. Kötüye kullanımı önle**
- IP başına istek sınırı
- Bütün site için günlük toplam soru sınırı
- Sağlayıcıdaki harcama limiti son emniyet
- Limit dolunca kibar bir mesaj göster

**8. Yayınla ve dene**
- Docker destekleyen bir sunucuya koy, HTTPS açık olsun
- Anahtarı sunucunun gizli değişkenlerine yaz
- Telefondan dene, saldırı sorularını canlıda da dene

**[EK] Plan incelemesinden**
- **Salt okunur konteyner ile kayıtlar çelişiyor.** `runs/` ve DuckDB'nin geçici klasörü için yazılabilir ayrı bir alan (volume ya da tmpfs) tanımla.
- Agent senkron çalışır ve bir dakikaya kadar sürebilir. FastAPI'nin olay döngüsünü kilitleme (ucu `def` ile yaz ya da iş parçacığında çalıştır). Aynı anda çalışan soru sayısına sınır koy.
- Günlük soru sayacı yeniden başlatmada sıfırlanmasın.
- `GET /health` ucu ekle.
- Kullanıcı sorularını kaydediyorsan sayfada söyle ve IP adresini açık hâliyle saklama.

**Fazın çıktısı**
- Herkese açık demo adresi
- Dockerfile ve docker-compose.yml
- Tek sayfalık arayüz
- Canlı kullanım kayıtları

**Sık yapılan hatalar**
- İstek sınırı olmadan linki paylaşmak
- Anahtarı tarayıcı koduna koymak: herkes görür
- Vakti grafiğe ve animasyona harcamak; bunlar "olursa güzel" listesinde

**KAPI 7**
- [ ] Başka bir cihazdan demo açılıyor ve soru cevaplıyor
- [ ] Cevap, tablo ve SQL üçü de görünüyor
- [ ] Sınır aşılınca istek reddediliyor
- [ ] Konteyner root ile çalışmıyor
- [ ] Saldırı soruları canlıda da sonuçsuz kalıyor
- [ ] **[EK]** Salt okunur konteynerde kayıtlar yazılabiliyor

**Eksik varsa**
Bilgisayarında çalışıp sunucuda çalışmıyorsa sırayla ortam değişkenlerini, su.duckdb dosyasının yolunu ve dosya izinlerini kontrol et.

**Geçiş işlemleri**
- Etiket komutunu hazırla: git tag v1.0
- Demo adresini README'nin en üstüne koy
- 20 saniyelik ekran kaydını şimdi al, demo çalışırken

---

## Faz 8: README, blog, LinkedIn, CV

Yaptığını, bir işe alımcının iki dakikada, bir mühendisin on dakikada anlayacağı hâle getir.



**1. README'nin ilk ekranı**
- README İngilizce yazılır
- Tek cümle: ne yapıyor?
- Demo adresi ve kısa kayıt
- Çalıştırma komutu

**2. Sonuç tablosu**
- Tek çağrı ve agent yan yana
- Doğruluk, ortalama adım, maliyet, süre, reddetme
- İlk ve son agent puanı

**3. Güvenlik bölümü**
- 10 saldırı, sonuç ve durduran katman
- Katmanların kısa çizimi
- Neleri kapsamadığını da yaz

**4. Sınırlar ve yanlışlar**
- Yanlış kalan sorular ve nedenleri
- Verinin son güncellenme tarihi
- 11 ilçe kapsam notu

**5. Kaynak ve lisans**
- Dört veri setinin bağlantısı
- İzmir Büyükşehir Belediyesi / İZSU, CC BY 4.0
- Veride yaptığın değişiklikler
- Kendi kodunun lisansı

**6. Blog yazısı**
- Başlık: "Framework kullanmadan bir veri analisti agent'ı yazdım: 30 soruda nerede takıldı?"
- Akış: soru, kurulum, sonuç, 2-3 hata hikâyesi, agent'a gerek var mıydı?

**7. LinkedIn kaydı**
- 20 saniye: agent hatalı SQL yazar, hatayı görür, düzeltir
- İlk satırda sonucu söyle
- Demo ve repo bağlantısı

**8. CV cümlesi**
- "Türkçe soruları SQL'e çeviren agent'ı framework'süz geliştirdim; 30 soruda %__ doğruluk (tek LLM çağrısı: %__), 10 saldırının 10'u engellendi."
- Boşluklara yalnızca ölçtüğün sayı

**Fazın çıktısı**
- Tamamlanmış README
- Yayınlanmış blog yazısı
- LinkedIn gönderisi ve kayıt
- CV'de tek cümle
- [EK] İsteğe bağlı: test setini İngilizce kartıyla Hugging Face Dataset olarak hazırla. Yükleme komutunu bana ver, ben çalıştırayım.

**Sık yapılan hatalar**
- Sınırları saklamak: mülakatta ilk sorulan şey onlardır
- Ölçülmemiş sayı yazmak
- README'yi en sona bırakıp yarım bırakmak

**KAPI 8**
- [ ] Boş bir klasöre klonladın, yalnızca README'ye bakarak çalıştırdın
- [ ] 30 soruluk tablo README'de, iki sistem yan yana
- [ ] 10 saldırının sonucu README'de
- [ ] Demo adresi açık
- [ ] Başarısız sorular ve sınırlar yazılı

**Eksik varsa**
Repoyu projeyi bilmeyen birine ver ve izle. Nerede duruyorsa README'nin eksik yeri orasıdır.

**Bitiş işlemleri**
- Blogu ve LinkedIn gönderisini yayınla
- CV'yi güncelle
- Demonun harcamasını ilk hafta her gün kontrol et

---

## Projenin bitişi

### Bitti listesi

- Repo tek komutla çalışıyor
- 30 soruluk sonuç tablosu README'de, iki sistem yan yana
- 10 saldırının tamamı engelleniyor
- Canlı demo açık
- README'de başarısız sorular ve sınırlar var

### Süre yetmezse

- Önce grafik aracını çıkar
- Sonra üretim tablosunu ve ona bağlı soruları çıkar; bunu Faz 2'de soruları dondurmadan önce yap
- Ölçümü ve güvenlik testlerini asla çıkarma: projeyi CV'lik yapan onlar

### Kapsam dışı: ekleme

- Kullanıcı girişi
- Dosya yükleme
- Sohbet geçmişi
- Çoklu agent
- Bunlar iyi fikir ama ikinci sürümün işi
