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

## Endpoint'ler
| Yol | Açıklama |
|---|---|
| `GET /collections` | Koleksiyonlar, hadis sayısı, diller, baskılar |
| `GET /collections/{slug}/sections` | Bölümler |
| `GET /collections/{slug}/hadiths/{no}?scheme=` | Tek hadis (varsayılan numara sistemi `fawaz.hadithnumber`; diğerleri `fawaz.arabicnumber`, `fawaz.reference`) |
| `GET /collections/{slug}/sections/{no}/hadiths?page=&per_page=` | Bölümdeki hadisler |
| `GET /search?q=&lang=ar\|tr&collection=&grade=&scholar=` | Arama |
| `GET /random?collection=&grade=&scholar=` | Rastgele hadis |
| `GET /read/unique?page=&per_page=&include_zawaid=` | Tekrarsız okuma: Buhârî, Zebîdî'nin *et-Tecrîdü's-Sarîh* sırasıyla |

`grade` şu değerlerden biri olur: `sahih`, `hasen`, `zayif`, `mevzu`, `diger`. Bu değer derece metninden türetilir; orijinal derece metni de yanıtta gelir. Kurallar: `hadis/normalize.py`.

## Tekrarsız okuma (Tecrîd-i Sarîh)
- Kaynak: OpenITI `0893IbnAhmadZaynDinSharji.TajridSarih` (sabitlenmiş commit). Lisans: CC BY-NC-SA 4.0 (ticari olmayan kullanım, kaynak gösterilmeli).
- Her madde kaynakta "(بخاري: N)" ile Buhârî numarasını verir. Bağlantı bu numarayla kurulur ve Türkçe metin `tur-bukhari`'den gelir.
- `include_zawaid=true` ile editör ed-Dağıstânî'nin eklediği 88 zevâid hadis de gelir. Bunlar Zebîdî'nin aslında yoktur.
- Numarasız ya da metni düşük örtüşen maddeler `reports/tajrid-raporu.md` dosyasında listelenir.
- Import: `uv run python -m hadis.importers.openiti_tajrid --md reports/tajrid-raporu.md` (fawaz importundan sonra çalıştırılır).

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
