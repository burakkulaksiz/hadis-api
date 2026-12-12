# Kişisel Hadis API'si

Kişisel kullanım için hadis API servisi. Faz 1: Kütüb-i Sitte + Muvatta (7 kitap), Arapça + Türkçe, sıhhat dereceleriyle.

## Çalışma kuralları

1. **Teknoloji kararları kullanıcıya sorulur.** Dil, framework, veritabanı, hosting, kütüphane vb. için tek başına karar verme. 2-4 seçenek sun; her birinin artı/eksisini 1-2 satırla yaz. Önerileni ilk sıraya koy ve "(Önerilen)" diye işaretle. Cevap gelmeden o kısma geçme.
2. **Kısa ve taranabilir yaz.** Kullanıcı çoğunlukla telefondan bağlanıyor.
3. **Hadis verisini asla hafızadan yazma.** Metin, numara ve sıhhat dereceleri yalnızca kaynak veri setlerinden gelir. Test fixture'ları da gerçek veriden alınır.
   - **Yapay zekâ tercümesi (kullanıcı onayı, 2026-12-10):** Kaynakta Türkçesi olmayan metinler için Claude tercümesi yapılabilir. Şartlar:
     ayrı bir katman olarak saklanır (kaynak tercümelerle karışmaz); her yerde "Yapay zekâ tercümesi · bir âlim tarafından kontrol edilmedi"
     etiketi taşır; Arapça asıl her zaman yanında gösterilir; hangi kaynak metinden ve ne zaman çevrildiği kaydedilir.
     Hafızadan metin yazılmaz, yalnızca kaynaktaki metin çevrilir.
   - **Açıklama metinleri** (usul terimleri, âlim tanıtımları, ekran açıklamaları) proje tarafından yazılabilir; "proje açıklaması"
     olarak etiketlenir ve hadis metni alıntılamaz.
4. **Kaynak veri değiştirilmez.** Arama için normalize edilmiş ayrı alanlar üretilebilir; orijinal metin olduğu gibi saklanır.
5. **Köken (provenance) tutulur.** Her kaydın kaynağı, baskısı (edition) ve sürümü veritabanında saklanır.
6. **Küçük adımlar.** Anlamlı commit'ler; her aşama sonunda kısa özet.
7. **Ağ erişimi takılırsa** alternatif yollarla vakit kaybetme; kullanıcıya hangi domain'e izin vermesi gerektiğini söyle.

## Bekleyen kararlar (kullanıcıya tekrar sorulacak)

- **Yeni hadis kitapları + yapay zekâ tercümesi** (Riyâzü's-Sâlihîn, Bulûğu'l-Merâm, el-Edebü'l-Müfred, Dârimî, Mişkât, Müsned…):
  Claude API toplu tercüme (Batch) mi, oturum içi tercüme mi; model seçimi; API anahtarı. (2026-12-10'da ertelendi.)
- **Arapça şerhlerin isteğe bağlı tercümesi** (Fethu'l-Bârî, Nevevî'nin Müslim şerhi, Tuhfetü'l-Ahvezî…): şerh metinlerini hadislere
  bağlama + "Şerhi Türkçe oku" ile anında tercüme ve saklama. (2026-12-10'da ertelendi.)
- **Riyâzü's-Sâlihîn Türkçe (HadisKitaplari.com GitHub):** lisans yok; depo sahibinden izin istenebilir.
- **Sünnet-i Seniyye 2. aşama:** 349 madde canlıda (HadeethEnc). Hedef 1000: kalan ~650 madde Buhârî/Müslim Türkçesinden
  derlenecek (sahih/hasen, `scripts/build_sunnetler.py`, kimlikler kalıcı). (2026-12-12'de kullanıcı "şimdilik yeter" dedi.)
- **Risale-i Nur:** kullanım şekli konuşulacak (hadis ↔ Risale bağlantısı önerildi; telif ~2030 sonuna kadar olabilir, lügat,
  okuma bölümü, konu bağlantısı). Sorular: amaç, baskı (Söz/Envar/Yeni Asya), tam metin mi alıntı+bağlantı mı. (Ertelendi.)

## Faz 1 kaynağı: fawazahmed0/hadith-api

- Repo: https://github.com/fawazahmed0/hadith-api — Lisans: Unlicense
- jsDelivr CDN üzerinden JSON, API anahtarı yok.
- Baskı listesi: https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions.json
- Endpoint yapısı, JSON şeması ve `grades` alanı README'den öğrenilir; varsayım yapılmaz.
- Fallback: `.min.json` başarısız olursa `.json` dene (ya da tersi).

| # | Kitap | Türkçe baskı |
|---|-------|--------------|
| 1 | Sahîh-i Buhârî | tur-bukhari |
| 2 | Sahîh-i Müslim | tur-muslim |
| 3 | Sünen-i Ebû Dâvûd | tur-abudawud |
| 4 | Sünen-i Tirmizî | tur-tirmidhi |
| 5 | Sünen-i Nesâî | tur-nasai |
| 6 | Sünen-i İbn Mâce | tur-ibnmajah |
| 7 | Muvatta (İmam Mâlik) | tur-malik |

Her kitap için: Arapça (harekeli + harekesiz), Türkçe tercüme, bölüm (section) bilgisi, sıhhat dereceleri.
- Derecelerde dereceyi veren âlimin adı mutlaka saklanır (bir hadise birden çok âlim farklı derece verebilir).
- Arapça ↔ Türkçe eşleştirme hadis numarasıyla yapılır. Eşleşmeyen/eksik kayıtlar raporlanır, sessizce atlanmaz.

## Faz 1 API özellikleri

- Koleksiyon listesi (ad, hadis sayısı, mevcut diller)
- Koleksiyonun bölümleri
- Koleksiyon + numara ile tek hadis (Arapça + Türkçe + dereceler)
- Bölümdeki hadisler (sayfalı)
- Arama: Arapça harekesiz/normalize metin, Türkçe tam metin; koleksiyon ve derece filtresi
- Rastgele hadis (koleksiyon ve derece filtresi)

## Doğrulama

- Import betiği idempotent.
- Import sonrası her koleksiyonun kayıt sayısı kaynaktakiyle karşılaştırılır.
- API endpoint'leri için temel testler.

## Gelecek fazlar (şema bunlara hazır olmalı)

- **HadeethEnc** (https://hadeethenc.com, API: https://hadeethenc.com/api/v1): Seçilmiş sahih hadislerin Türkçe tercümesi + kısa şerh. Excel/CSV/SQLite indirilebilir. Şartlar: içerik değiştirilmez, kaynak (HadeethEnc.com) ve sürüm numarası belirtilir. Ortak hadislerde "şerh" katmanı.
- **sunnah.com API** (github.com/sunnah-com/api): Arapça + İngilizce, anahtar gerekli. İbn Huzeyme, İbn Hibbân, Müstedrek, Musannef'ler, Bulûğu'l-Merâm vb.
- **OpenITI** (https://github.com/OpenITI, sürümler Zenodo'da): Ham Arapça külliyat, mARkdown, hadislere bölünmemiş → ayrıştırma gerekir. Müsned, Beyhakî, Taberânî, Fethu'l-Bârî.
- **Diyanet "Hadislerle İslam"** (hadislerleislam.diyanet.gov.tr): API yok, yalnızca referans.
- Uzun vade: Dârimî, Müsned-i Ahmed, Sahîh İbn Huzeyme, Sahîh İbn Hibbân, Müstedrek, es-Sünenü'l-kübrâ (Beyhakî), Musannef (Abdürrezzâk, İbn Ebî Şeybe), el-Mu'cemü'l-kebîr (Taberânî), Riyâzü's-Sâlihîn, Mişkât, Câmiu'l-Usûl, Bulûğu'l-Merâm. Şerhler: Fethu'l-Bârî, Umdetü'l-Kārî, Nevevî'nin Müslim şerhi.

### Şema ilkeleri

- Aynı hadisin farklı koleksiyonlardaki rivayetleri birbirine bağlanabilir.
- Bir hadisin birden fazla numara sistemi olabilir.
- Tercüme ve şerh katmanları (dil + kaynak) eklenebilir.
