# Kale Ofis — eklentisiz Pinterest RSS

Bu depo sadece mevcut herkese açık ürün bilgileri ve RSS oluşturma kodu içerir. Günlük yayın GitHub Actions üzerinden hazırlanır ve GitHub Pages üzerinde sunulur.

## Kurulum durumu

Depo ve GitHub Pages yayın kaynağı hazır. İlk canlı yayın ve Pinterest bağlantısı kurulum sırasında ayrıca doğrulanmalıdır.

1. `ofiskale-glitch/kale-ofis-pinterest-rss` adlı boş, public depo oluşturun ve buradaki dosyaları kök dizine aktarın.
2. Settings → Pages → Source: GitHub Actions seçin.
3. `Pinterest RSS — daily release` workflow'unu bir kez çalıştırın; tüm adımların başarılı olduğunu doğrulayın.
4. GitHub Pages'in döndürdüğü canlı adresteki `pinterest.xml` dosyasının 10 öğe, tekil GUID ve görseller içerdiğini doğrulayın.
5. Pinterest → Ayarlar → Toplu Pin oluştur → RSS Akışını Bağla. Canlı RSS adresini ve Ofis Mobilyaları panosunu seçip kaydedin. Kabul edildiğini ve ardından ilk Pin'leri doğrulayın.

## Davranış

- İstanbul takvim gününde en fazla 10 yeni ürün RSS'e eklenir; tekrar çalıştırma aynı gün ikinci parti üretmez.
- Çalışma saatleri 09.17 ve 12.17 Türkiye saatidir; ikinci çalışma aynı partinin hata sonrası yeniden yayınlanmasını sağlar. GitHub zamanlayıcısı gecikebilir.
- Geçmiş önce Git'e kaydedilir, sonra feed yayına çıkar. Yayın başarısızsa sonraki çalıştırma aynı kayıtları yeniden sunar. Günlerce kesinti olursa kaçırılan günler için yeni ürün patlaması yapılmaz.
- Akış son 200 kaydı tutar; görülmüş ID ve bağlantılar kalıcı geçmişte tutulur. Pinterest'in gecikmeli okumasında biriken öğeleri birlikte yayınlaması mümkündür: 10 sınırı RSS'e eklenen yeni ürün sayısıdır, Pinterest'te kesin saat/adet garantisi değildir.
- Eski katalogdaki 1.171 ürün tedbir amaçlı başlangıçta dışlanır. Bu liste birebir Pin envanteri değildir; eski Pin'lerin tekrarını azaltır ama daha önce elle paylaşılmış başka ürünlerin durumunu doğrulamaz.
- Stok dışı, sıfır fiyatlı, görselsiz ve DENEME/test ürünler atlanır. Link ve görseller yalnızca kaleofis.com alan adından alınır.
- Paylaşılmamış uygun ürün kalmazsa geçmiş başa sarılmaz; yeni ürün beklenir.
- `state.json` silinmez veya sıfırlanmaz. Dosya yoksa/bozuksa otomasyon hata vererek durur.
- Yeni WordPress eklentisi, PHP kodu, Pinterest API anahtarı veya Buffer kotası gerekmez.
- Pinterest'in RSS kabulü ve ilk gerçek Pin, canlı bağlantı kurulduktan sonra ayrıca doğrulanmalıdır.
- Public GitHub depolarında uzun süre etkinlik olmazsa GitHub zamanlanmış workflow'ları devre dışı bırakabilir; Actions durumunu arıza incelemesinde kontrol edin.

## Kontroller

`python -m unittest discover -p 'test_*.py' -v`

`python rss_builder.py --catalog catalog_sample.xml --check`

Bu kontroller canlı paylaşım yapmaz; geçmiş dosyasını değiştirmez.
