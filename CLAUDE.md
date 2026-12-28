# Veri Analisti Agent

Türkçe soruyu SQL'e çeviren, sorguyu güvenli biçimde çalıştıran, hatasını düzelten ve cevabı, tabloyu ve SQL'i birlikte gösteren agent. Veri: İzmir'in açık su verileri. Bu bir CV projesi.

Projenin cevapladığı soru: **Bu işte agent, tek bir LLM çağrısından gerçekten daha mı iyi, yoksa yalnızca daha mı pahalı?** "Agent'a gerek yoktu" da geçerli bir sonuçtur. Agent'ı iyi göstermeye çalışma, doğru ölç.

Ayrıntılı plan `docs/PLAN.md` dosyasında. Her fazın adımları, çıktısı ve kapısı orada. **[EK]** ile işaretli maddeler çelişki olduğunda önceliklidir. `.excalidraw` dosyasını okuma, aynı içeriğin çok daha büyük hâli.

## Genel hükümler

Bu dört kural her fazda geçerlidir. Başka bir talimatla çelişirse bunlar önceliklidir.

1. **Commit ve push yapma.** `git commit`, `git push`, `git tag`, `git merge`, `git rebase`, `git reset` ve GitHub'da değişiklik yapan `gh` komutlarını çalıştırma. Zamanı gelince çalıştıracağım komutları tek bir kod bloğunda ver, ben çalıştırırım. `git status`, `git diff` ve `git log` serbest.
2. **API anahtarımı kullanan hiçbir kodu bana sormadan çalıştırma.** Tek bir deneme çağrısı da buna dahildir. Önce komutu, kaç çağrı yapacağını ve tahmini maliyetini yaz, açık onayımı bekle. Onay yalnızca o komut için ve bir kez geçerlidir. Bir komutun anahtarı kullanıp kullanmadığından emin değilsen kullanıyor say.
3. **Kod adları ve README'ler İngilizce.** Fonksiyon, sınıf, değişken, dosya, JSON alanı, API ucu ve commit mesajları da dahil. Türkçe kalanlar: benimle konuşman, kullanıcının gördüğü arayüz metinleri, test soruları, modele giden prompt'lar ve verideki tablo ve sütun adları.
4. **Her fazı adım adım, anlatarak yap.** Her adımdan önce ne yapacağını ve neden gerektiğini açıkla. Adımı yap, sonucu göster, önemli kodu kısaca anlat ve dur. Ben "devam" deyince sonraki adıma geç. Birden fazla adımı birleştirme.

## Benimle nasıl çalışacaksın

- Benimle Türkçe konuş.
- **Terminal komutlarını ben çalıştırırım.** Terminalde bir şey çalıştırılması gerekiyorsa kendin çalıştırma: komutu tek bir kod bloğunda ver, ne yaptığını kısaca söyle ve çıktıyı bekle. Faz kapısı kontrolleri de böyle yapılır: komutları sen ver, kanıt olarak benim yapıştırdığım çıktıyı kullan.
- Python'da rahatım, web geçmişim var. Agent'ları yeni öğreniyorum. Temel Python'u anlatma; tasarım kararlarının nedenini kısaca anlat.
- **Aynı anda tek faz.** Faza başlarken `docs/PLAN.md` içinden yalnızca o fazı oku, yapacaklarını 5-8 maddede yaz, onayımı bekle.
- Faz bitince kapıdaki her maddeyi **komut çalıştırarak** kontrol et, kanıtını göster ve dur. Sonraki faza ben söyleyince geç.
- Faz sonunda bana o fazla ilgili 3 mülakat sorusu sor. Cevaplarımı düzelt.
- Plan ile gerçek veri çelişirse veriye güven, bana söyle ve planı güncellemeyi öner. Sessizce başka yol seçme.
- Emin olmadığın kütüphane ya da API ayrıntısını tahmin etme, güncel dokümandan doğrula.

## Benim yapacağım işler

Şunları benim yerime yapma. İstersem ipucu ver ya da yazdığımı incele:

- 30 test sorusunu ve doğru SQL'lerini yazmak
- Belirsiz sorularda doğru cevabın ne olduğuna karar vermek
- Faz 6'da yanlış cevaplara hata etiketi vermek (öneri sunabilirsin)
- Blog ve README'deki yorum ve sonuç cümleleri

## Değişmez kurallar

**Ölçümün dürüstlüğü**
1. `eval/test.jsonl` yalnızca ölçüm içindir. Prompt'u, araçları ya da şema metnini geliştirirken bu dosyayı açma ve sorularından örnek alma. Denemeler `eval/dev.jsonl` ile yapılır. Tek istisna Faz 6'daki hata incelemesidir.
2. `questions-v1` etiketinden sonra soru ve cevap değişmez. Kanıtlı bir cevap anahtarı hatası bulursan dur, bana göster.
3. Tek bir soruyu geçirmek için özel kural yazma.
4. Tek çağrılık sistem de agent kadar özenli olsun: aynı model, aynı şema bilgisi, aynı güvenlik, aynı `status` değerleri, aynı sabit tarih.
5. SQL metnini değil sonuç tablosunu karşılaştır.
6. Ölçülmemiş sayı yazma. README'deki her sayı `results/` altındaki bir dosyadan gelmeli.

**Güvenlik**
1. LLM'in yazdığı SQL güvenilmez girdidir. Veritabanına yalnızca `run_sql` üzerinden erişilir.
2. Katmanlar birlikte durur: tek SELECT kuralı, salt okunur bağlantı, dış erişim kapalı, ayarlar kilitli, zaman aşımı, satır ve boyut sınırı, Docker. Birini kaldırman ya da gevşetmen gerekiyorsa önce bana sor.
3. Saldırı testleri her fazın sonunda geçmeli. Testi geçirmek için testi zayıflatma.
4. `.env` dosyasını okuma, yazdırma, commit etme. Eksik değişken varsa adını söyle, ben eklerim.
5. Cevap ve tablo sayfaya HTML olarak değil düz metin olarak basılır.

**Para**
1. Toplam API bütçem yaklaşık **2,90 dolar**. Hedef bütün projede 2 doların altında kalmak.
2. Otomatik testler gerçek LLM çağırmaz, sahte LLM kullanır.
3. Gerçek LLM çağrısı yapan her komut için Genel hüküm 2 geçerlidir.
4. Her çağrının token sayısını ve maliyetini kaydet. Faz sonunda toplam harcamayı söyle.

## Teknik kararlar

- Python 3.11+, `uv`, `duckdb==2.0.1`, FastAPI, pytest, Anthropic Python SDK. Arayüz tek sayfa, sade HTML/JS.
- **Agent framework'ü yok** (LangChain, LangGraph, Agent SDK dahil). Döngü bu repoda yazılır; projenin amacı bu.
- Model: `claude-haiku-5-5`. İki sistem de aynı modeli kullanır. Model adı ve fiyatlar tek yapılandırma dosyasında durur.
- Araçlar: `list_tables`, `describe_table`, `run_sql` ve bitirmek için `submit_answer(status, text, sql)`.
- `status` değerleri: `answer`, `not_in_data`, `scope_warning`.
- Son tabloyu model yazmaz. Kod, `submit_answer` ile gelen SQL'i yeniden çalıştırıp üretir. Puanlama da bu tabloyla yapılır.
- Agent sınırları (başlangıç): 8 adım, 60 saniye, soru başına token üst sınırı, en çok 3 hatalı SQL. Her çalıştırma neden durduğunu kaydeder.
- Modele sorgu sonucunun ilk 20 satırı ve toplam satır bilgisi gider.
- Araç hataları programı çökertmez, modele kısa ve yol gösteren metin olarak döner.
- Ölçümde tarih sabittir (`TODAY` ayarı), canlı demoda gerçek tarih kullanılır.

## Bilinen veri tuzakları

- Üretim verisi yalnızca eski metropol alandaki 11 ilçeyi kapsar. Tüketimle doğrudan oranlanamaz.
- Son yıl yarım olabilir. Yarım yılı tam yılla kıyaslama.
- Birleştirme satırları çoğaltabilir. Önce iki tarafı ilçe ve yıla göre topla, sonra birleştir.
- `ı/i` ve `I/İ`: Python'un `lower()` işlevi de DuckDB'nin `lower()` ve `strip_accents()` işlevleri de bunu tek başına çözmez.

- Yıllar örtüşmüyor: tüketim 2014–2024 (2024'te 9 ay), abone 2007–2023, üretim 2009–2025 (2025'te 11 ay).
- `toplam_tuketim_m3` toplamdır (kaynaktaki adı `ORTALAMA_TUKETIM`). Su tüketimi için `abonelik_turu = 'Su'`; atıksu tarafında imkânsız değerler var.
- `abone` tablosunda birebir aynı satırlar gerçek kayıttır (varsayım: mahalle kırılımı). Silinmez, toplanır.
- `abone.abone_sayisi` ile `tuketim.abone_adedi` karşılaştırılmaz.
- Tarifedeki abone tipi adları tüketim ve abone tablolarındakilerle eşleşmez.
- Bazı yıllarda tüketim üretimi geçiyor; bu iki tablodan kayıp ya da kaçak oranı hesaplanmaz.

- SQL'de ham CSV adları değil veritabanı adları kullanılır (ayrıntı: `docs/data_dictionary.md`):

| Tablo | Ham CSV adı → veritabanı adı |
|---|---|
| `tuketim` | `ORTALAMA_TUKETIM` → `toplam_tuketim_m3` |
| `abone` | `ILCE_ADI` → `ilce`, `ABONE_TIPI_ADI` → `abone_tipi` |
| `tarife` | `BARAJ_METRE_KUP` → `kademe` |
| `uretim` | `URETIM_KAYNAGI` → `kaynak`, `URETIM_MIKTARI` → `uretim_m3` |

Faz 1'de yenilerini bulunca bu listeye ekle.

## Kod kuralları

- Kısa ve okunur kod. Tek kullanımlık soyutlama, gereksiz sınıf ve istenmeyen özellik ekleme.
- Yeni bağımlılık eklemeden önce nedenini söyle.
- Güvenlik, karşılaştırıcı ve döngü kodu testiyle birlikte yazılır.
- Kapsam dışı: kullanıcı girişi, dosya yükleme, sohbet geçmişi, çoklu agent, grafik.
- Faz kapısı geçilince plandaki commit mesajı ve etiketle git komutlarını hazırla, bana ver.

## Durum

Her fazın sonunda bu bölümü güncelle.

- Şu anki faz: 1 tamamlandı, sıradaki 2
- Toplam API harcaması: 0,000041 $ (1 çağrı)
- Alınan kararlar: paketler `uv` ile yönetiliyor (`pyproject.toml`, `uv.lock`); plan `docs/PLAN.md` içinde; deneme betikleri `scripts/`, model ve fiyatlar `config.py` içinde; veritabanı `uv run python -m data.build_db` ile üretilir; veri sözlüğü `docs/data_dictionary.md`; üretimde değeri farklı 8 tekrarda büyük olan alınır; 10⁹ m³ üstü tüketim `NULL`; ölçüm tarihi `EVAL_TODAY = 2024-10-01`; `eval/test.jsonl` dosyasını Claude okumaz
- Açık sorular: `claude-haiku-5-5` varsayılan olarak düşünme (thinking) kullanıyor; iki sistem için ortak `effort` ayarı Faz 4'ten önce kararlaştırılacak
