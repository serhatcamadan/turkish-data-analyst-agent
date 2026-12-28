"""Table descriptions the model sees, taken from docs/data_dictionary.md."""

TABLES = {
    "tuketim": {
        "summary": "Aylık su tüketimi: yıl, ay, ilçe, mahalle ve abone tipine göre. 2014–2024.",
        "columns": {
            "yil": "Yıl",
            "ay": "Ay (1–12)",
            "ilce": "İlçe, büyük harfle ve Türkçe karakterlerle",
            "mahalle": "Mahalle",
            "abonelik_grubu": "Konut, Konut Dışı, Sanayi, Sulama, Tarım Hayvan; boş olabilir",
            "abonelik_turu": "'Su' ya da 'Atıksu'",
            "abone_tipi": "Ayrıntılı abone tipi",
            "abone_adedi": "Satırdaki abone sayısı (o ay)",
            "toplam_tuketim_m3": "Bu abonelerin o aydaki toplam tüketimi (m³)",
        },
        "notes": [
            "2024 yılında yalnızca Ocak–Eylül var; tam yıllarla kıyaslama.",
            "Su tüketimi için abonelik_turu = 'Su' filtresi kullan. Atıksu satırlarını ekleme.",
            "toplam_tuketim_m3 bir toplamdır, ortalama değildir. Toplamak için sum() kullan.",
        ],
    },
    "abone": {
        "summary": "Yıllık abone sayıları: ilçe ve abone tipine göre. 2007–2023.",
        "columns": {
            "yil": "Yıl",
            "ilce": "İlçe, büyük harfle ve Türkçe karakterlerle",
            "abone_tipi": "Abone tipi",
            "abone_sayisi": "Parçadaki abone sayısı",
        },
        "notes": [
            "Aynı yıl, ilçe ve tip için birden fazla satır vardır: her zaman sum(abone_sayisi) al.",
            "Bu sayıyı tuketim.abone_adedi ile karşılaştırma.",
        ],
    },
    "tarife": {
        "summary": "Su ve atıksu birim fiyatları: tarih, abone tipi ve kademeye göre.",
        "columns": {
            "gecerlilik_tarihi": "Fiyatın geçerli olmaya başladığı tarih",
            "tur": "'SU', 'ATIK SU' ya da 'KÖP'",
            "abone_tipi": "Tarife abone tipi",
            "kademe": "Tüketim kademesi, kaynaktaki yazımıyla",
            "kademe_alt_m3": "Kademenin alt sınırı",
            "kademe_ust_m3": "Üst sınır; 'üstü' kademelerinde boş",
            "su_fiyati": "Su birim fiyatı (TL/m³ olduğu varsayılır)",
            "atiksu_fiyati": "Atıksu birim fiyatı (TL/m³ olduğu varsayılır)",
        },
        "notes": ["Abone tipi adları tuketim ve abone tablolarındakilerle aynı değildir."],
    },
    "uretim": {
        "summary": "Aylık su üretimi: baraj, kuyu ve arıtma tesisine göre. 2009–2025.",
        "columns": {
            "yil": "Yıl",
            "ay": "Ay (1–12)",
            "kaynak": "Baraj, kuyu grubu ya da arıtma tesisi",
            "uretim_m3": "Üretilen su (m³)",
        },
        "notes": [
            "2025 yılında 11 ay var.",
            "İlçe bilgisi yoktur. Yalnızca eski metropol alanındaki 11 ilçeyi kapsar.",
            "Tüketimle oranlanamaz; kayıp ya da kaçak oranı hesaplanamaz.",
        ],
    },
}
