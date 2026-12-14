# Hadis API

Kişisel hadis API'si. Faz 1: Kütüb-i Sitte + Muvatta. Arapça (harekeli/harekesiz), Türkçe tercüme ve âlim bazlı sıhhat dereceleri.
Veri kaynağı: [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api) (Unlicense).

## Kurulum
```bash
uv sync
uv run python -m hadis.importers.fawaz          # indir + içe aktar + sayım kontrolü (~15 sn)
uv run python -m hadis.verify --md reports/import-raporu.md
uv run uvicorn hadis.api:app --reload
```
Doküman: http://localhost:8000/docs. Veritabanı varsayılan olarak `data/hadis.db` dosyasında; `HADIS_DB` ortam değişkeniyle değiştirilebilir.

## Web arayüzü
Telefon öncelikli sayfalar: `/` (tekrarsız okuma ve ilerleme), `/oku/{kitap}`, `/hadis/{kitap}/{no}`, `/ara`.
- Giriş şifresi: `HADIS_WEB_PASSWORD`, tanımlı değilse `HADIS_API_KEY`. İkisi de yoksa giriş kapalıdır (yerel geliştirme).
- Okuma ilerlemesi ayrı, yazılabilir bir SQLite dosyasında tutulur: `HADIS_USER_DB` (canlıda Fly volume `/data/user.db`).
- Jinja şablonları + htmx (`hadis/static/htmx.min.js`, sürüm 2.0.4, projeye gömülü).
- Tasarım: Tailwind CSS v4 + DaisyUI v5 (temalar: emerald / dim, sistem temasına göre). Kaynak `hadis/static/src/app.css`;
  derlenmiş `hadis/static/app.css` depoda tutulur ve Docker build'inde yeniden üretilir. Yerelde: `npm ci && npm run build:css`.
- Yer imleri ve notlar: kartlardaki "☆ Kaydet" / "✎ Not"; liste `/isaretler`. Kalıcı anahtar koleksiyon + numaradır.
- Kullanıcı verisi dışa aktarma: `/yedek` (giriş gerekir) ve `/export/userdata` (API anahtarı gerekir).
- Haftalık yedek: `.github/workflows/backup.yml` her pazartesi `/export/userdata`'yı indirir, Actions artifact olarak 90 gün saklar (elle de çalıştırılabilir).

## Endpoint'ler
| Yol | Açıklama |
|---|---|
| `GET /collections` | Koleksiyonlar, hadis sayısı, diller, baskılar |
| `GET /collections/{slug}/sections` | Bölümler |
| `GET /collections/{slug}/hadiths/{no}?scheme=` | Tek hadis (varsayılan numara sistemi `fawaz.hadithnumber`; diğerleri `fawaz.arabicnumber`, `fawaz.reference`) |
| `GET /collections/{slug}/sections/{no}/hadiths?page=&per_page=` | Bölümdeki hadisler |
| `GET /search?q=&lang=ar\|tr&collection=&grade=&scholar=` | Arama |
| `GET /random?collection=&grade=&scholar=` | Rastgele hadis |
| `GET /read/unique?collection=&page=&per_page=&include_zawaid=` | Tekrarsız okuma (Kütüb-i Sitte geneli) |
| `GET /read/unique/summary` | Her kitapta tekrarsız listede kaç hadis olduğu |

`grade` şu değerlerden biri olur: `sahih`, `hasen`, `zayif`, `mevzu`, `diger`. Bu değer derece metninden türetilir; orijinal derece metni de yanıtta gelir. Kurallar: `hadis/normalize.py`.

## Konu konu okuma (Câmiu'l-Usûl)
- Kaynak: İbnü'l-Esîr, *Câmiu'l-Usûl* (OpenITI `0606IbnAthirMajdDin.JamicUsul`, sabit commit). İbrahim Canan'ın *Kütüb-i Sitte* tercümesinin dayandığı Teysîru'l-Vüsûl bu eserin kısaltmasıdır, sıralama aynıdır.
- Konu ağacı (harf > kitap > bâb > fasıl > alt başlık), madde metni ve kitap kodları (خ م د ت س ط) kaynaktan gelir. Garîb (kelime) açıklamaları ve kitap sonundaki ekler alınmaz.
- Türkçe metin: her madde, kodlarındaki kitaplarda metin benzerliğiyle eşleştirilir; en yakın rivayetin Türkçesi gösterilir (hesaplanmış, skorla birlikte).
- Kitap kodu olmayan maddeler "Rezîn ilavesi" olarak işaretlenir.
- İbn Mâce ilavesi: Câmi' maddeleriyle eşleşmeyen İbn Mâce hadisleri (hesaplanmış).
- Başlıkların Türkçesi proje çevirisidir: `hadis/data/jamiusul_basliklar.json` (şimdilik harf, kitap ve bâb seviyeleri).
- Sayfalar: `/konular`, `/konu/{id}`, `/konu/{id}/oku`, `/konular/ibn-mace`. Rapor: `reports/jamiusul-raporu.md`.

## HadeethEnc (Türkçe)
- Kaynak: [HadeethEnc.com](https://hadeethenc.com/tr) Türkçe veri seti (SQLite indirmesi); sürüm numarası CSV başlığından okunur ve her kayıtla saklanır.
- Şart: içerik değiştirilmeden, kaynak ve sürüm belirtilerek yayınlanır. Şerh ve faydalar ayrı katmanlarda tutulur, kartlarda kapalı kutuda gösterilir.
- Konular (kategori ağacı) ve hadislerin konu üyelikleri kaynaktan; `/konular?tasnif=hadeethenc`, tek hadis `/hadeethenc/{no}`.
- Câmiu'l-Usûl bağlantısı (`hadis.importers.link_hadeethenc`, hesaplanmış): Câmi' maddelerinde "HadeethEnc'te de var" işareti;
  altı kitapta Türkçesi bulunamayan maddelerde HadeethEnc tercümesi gösterilir. HadeethEnc kartından Câmi' maddesine geçilir.

## Usul ve sözlük

- **Rozetler dokunulabilir:** derece, âlim, kitap, "Rezîn ilavesi", "hesaplanmış" gibi etiketlere dokununca açıklama paneli açılır (`/terim?q=…`).
- **Sözlük** (`/terimler`): ~100 usul terimi, kitap ve âlim; `hadis/data/terimler.json` (üretici: `scripts/build_terimler.py`). Metinler proje açıklamasıdır, hadis alıntılamaz.
- **Beykûniyye** (`/usul`): 34 beyit. Arapça OpenITI'den (CC BY-NC-SA 4.0, commit sabit); Türkçesi yapay zekâ tercümesi
  ("bir âlim tarafından kontrol edilmedi"), ayrı baskı `beykuniyye-yz-tr`; açıklamalar `beykuniyye-aciklama`
  (`hadis/data/beykuniyye_tr.json`). İçe aktarma: `python -m hadis.importers.openiti_bayquniyya`.
  Usul koleksiyonu arama, rastgele ve koleksiyon listesine karışmaz.

## Sünnet-i Seniyye

- `/sunnet`: günlük hayatta uygulanan sünnetler; 21 konu, günün sünneti, "Uyguluyorum" işareti (kullanıcı DB: `sunnah_practice`, yedeğe dahil).
- Veri: `hadis/data/sunnetler.json` (üretici: `scripts/build_sunnetler.py`). Her madde yalnızca (koleksiyon, numara) referansı ve
  proje tarafından yazılmış kısa başlık taşır; hadis metni, derece ve şerh veritabanından (HadeethEnc) gelir. Fıkhî hüküm yazılmaz.
- Yalnızca sahih/hasen hadisler; Docker build'de `python -m hadis.sunnah` her referansı doğrular. Madde kimlikleri (s001…) kalıcıdır.

## Risale-i Nur'daki hadisler

- `/risale`: Risale-i Nur'da geçen hadisler kitap kitap; her alıntıda Arapça, eRisale meali, kaynak notu ve **Risale'deki yorumu**
  (alıntının paragrafı + bir önceki ve bir sonraki paragraf), eRisale'ye bağlantı. Hadis kartlarında "Risale-i Nur'da" düğmesi.
- Kaynak: erisale.com herkese açık bölüm sayfaları (kişisel, ticari olmayan kullanım). Tam metin saklanmaz; site bir kez
  yavaşça tarandı, yalnızca alıntılar ve çevresindeki paragraflar `hadis/data/risale_hadisler.json`'a yazıldı
  (`scripts/extract_risale.py`). Şifreli kitap içeriği kullanılmaz.
- Hadis sayılan: sitenin "hadis" diye işaretlediği Arapça ibareler + kaynak notu hadis kaynağı gösteren "arabi" ibareler (`basis`).
- Kendi kitaplarımızla eşleştirme **hesaplanmıştır** (`python -m hadis.importers.risale`, `hadith_links.relation='risale_quote'`,
  yöntem ve skor `note`'ta). Eşleşmeyenler "kaynaklarımızda eşleşmedi" etiketiyle gösterilir. Risale koleksiyonu arama,
  rastgele ve koleksiyon listesine karışmaz.

## Tekrarsız okuma
Önerilen sıra: Buhârî → Müslim → Ebû Dâvûd → Tirmizî → Nesâî → İbn Mâce → Muvatta.

| Kitap | Dayanak |
|---|---|
| Buhârî | Zebîdî, *et-Tecrîdü's-Sarîh* (OpenITI). Kaynaktaki Buhârî numarasıyla. |
| Müslim | Humeydî, *el-Cem' beyne's-Sahîhayn* (OpenITI): yalnızca Müslim'in ferdi olanlar. Kategori kaynaktan gelir; Müslim numarası hesaplanmış eşleşmeden (skor ≥ 0.5). |
| Ebû Dâvûd | Zubair Ali Zai'nin Buhârî/Müslim atfı olan hadisler çıkarılır. |
| Diğerleri | Kaynağa dayalı tekrar verisi yok; hepsi gösterilir. |

Raporlar: `reports/tajrid-raporu.md`, `reports/humaydi-raporu.md`.

### Tecrîd-i Sarîh
- Kaynak: OpenITI `0893IbnAhmadZaynDinSharji.TajridSarih` (sabitlenmiş commit). Lisans: CC BY-NC-SA 4.0 (ticari olmayan kullanım, kaynak gösterilmeli).
- Her madde kaynakta "(بخاري: N)" ile Buhârî numarasını verir. Bağlantı bu numarayla kurulur ve Türkçe metin `tur-bukhari`'den gelir.
- `include_zawaid=true` ile editör ed-Dağıstânî'nin eklediği 88 zevâid hadis de gelir. Bunlar Zebîdî'nin aslında yoktur.
- Numarasız ya da metni düşük örtüşen maddeler `reports/tajrid-raporu.md` dosyasında listelenir.
- Import sırası: `hadis.importers.fawaz` → `openiti_tajrid` → `openiti_humaydi` → `takhrij_links` → `openiti_jamiusul` → `hadeethenc` → `link_hadeethenc`.

## Notlar
- Kaynak metinler değiştirilmeden saklanır. Arama, ayrı tutulan `text_normalized` alanında yapılır.
- Buhârî ve Müslim'de kaynakta derece yok. Proje kararı gereği bu iki kitabın tüm hadisleri koleksiyon düzeyinde sahih kabul edilir (`collection_grade`). Bu bilgi `grades` tablosuna yazılmaz. `grade=sahih` filtresi bu kitapları da kapsar; `scholar` filtresi verildiğinde koleksiyon düzeyindeki kabul uygulanmaz.
- `HADIS_API_KEY` tanımlıysa tüm veri uçları `X-API-Key` başlığı ister. `/health` ve `/docs` her zaman açıktır.
- Boş, eksik ya da bölümsüz kayıtlar `import_issues` tablosuna yazılır ve `reports/import-raporu.md` dosyasında listelenir.

## Test
```bash
uv run pytest
```
Fixture'lar gerçek kaynak dosyalardan kesit alınarak üretilir: `scripts/make_fixtures.py`.
