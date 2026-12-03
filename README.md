# Kale Ofis — eklentisiz Pinterest RSS

Bu depo yalnızca herkese açık ürün bilgileri ve RSS oluşturma kodu içerir. WordPress'e yeni eklenti veya PHP kodu eklenmez. Pinterest API anahtarı ve Buffer kotası kullanılmaz.

## Canlı kurulum — 3 Aralık 2026

- RSS: https://ofiskale-glitch.github.io/kale-ofis-pinterest-rss/pinterest.xml
- Pinterest panosu: Ofis Mobilyaları (Kaleofis). RSS bağlantısı Pinterest ayarlarında kaydedildi.
- İlk yayın çalışması başarılı: https://github.com/ofiskale-glitch/kale-ofis-pinterest-rss/actions/runs/47176885427
- İlk akışta 10 ürün, 10 farklı GUID ve 10 görsel doğrulandı.
- 11 test hem yerelde hem GitHub Actions üzerinde geçti.
- RSS'e eklenmesi, Pinterest'te Pin yayınlandığının teyidi değildir. İlk yayın Pinterest'in işleme süresine bağlıdır.

## Çalışma düzeni

Her gün Türkiye saatiyle 09.17'de en fazla 10 yeni ürün RSS'e eklenir. 12.17 çalışması hata sonrası yeniden yayınlamayı sağlar; aynı İstanbul takvim gününde ikinci ürün partisi eklemez. GitHub zamanlayıcısı gecikebilir.

Geçmiş önce Git'e kaydedilir, sonra akış yayına çıkar. Yayın başarısızsa sonraki çalıştırma aynı kayıtları yeniden sunar. Kaçırılan günler için toplu yeni ürün eklenmez.

Akış son 200 kaydı tutar; görülmüş ID ve bağlantılar kalıcı geçmişte tutulur. Pinterest geç okursa biriken öğeleri birlikte yayınlayabilir: 10 sınırı RSS'e eklenen yeni ürün sayısıdır, Pinterest'te kesin saat/adet garantisi değildir.

Eski katalogdaki 1.171 ürün ve bağlantı tedbir amaçlı dışlanır. Bu liste birebir Pin envanteri değildir; daha önce elle paylaşılan başka ürünlerin durumunu doğrulamaz. Stok dışı, sıfır fiyatlı, görselsiz ve DENEME/test ürünler atlanır. Yeterli yeni ürün kalmazsa geçmiş başa sarılmaz; yeni ürün beklenir.

## Bakım

- state.json silinmez veya sıfırlanmaz. Eksik/bozuk geçmiş otomasyonu durdurur.
- Actions sayfasında başarısız çalışmanın hatasını inceleyin. Onarım sonrası Run workflow aynı gün ek parti oluşturmaz.
- Settings → Pages kaynağı GitHub Actions olarak kalmalıdır.
- Pinterest → Ayarlar → Toplu Pin oluşturma bölümünde canlı RSS adresi ve Ofis Mobilyaları panosu kayıtlı olmalıdır.
- Yalnızca herkese açık ürün verilerini bu depoda tutun.

## Yerel kontroller

    python -m unittest discover -p 'test_*.py' -v
    python rss_builder.py --catalog catalog_sample.xml --check

Bu kontroller yayın yapmaz ve geçmiş dosyasını değiştirmez.
