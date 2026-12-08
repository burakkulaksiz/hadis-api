# fawazahmed0/hadith-api: veri yapısı

İnceleme tarihi: 2026-12-08. Dal: `@1`. Veriler jsDelivr'dan indirilen gerçek dosyalardan çıkarıldı.

## Endpoint'ler (README)
- `/editions` → tüm baskılar
- `/editions/{baskı}` → baskının tamamı
- `/editions/{baskı}/{no}` → tek hadis
- `/editions/{baskı}/sections/{no}` → tek bölüm
- `/info` → kitap bilgisi + dereceler (metin yok)
- Her endpoint `.json` ve `.min.json` olarak gelir; biri başarısız olursa diğeri denenir.

## Baskılar (editions.json)
Her kitapta üç baskı var:
- `ara-{kitap}`: Arapça, harekeli
- `ara-{kitap}1`: Arapça, harekesiz ("Diacritics removed for easier searching")
- `tur-{kitap}`: Türkçe

Alanlar: `name, book, author, language, has_sections, direction, source, comments, link, linkmin`. Türkçe baskılarda `author` alanı "Unknown", `source` alanı boş.

## Baskı dosyası şeması
```
{ metadata: { name, sections: {"no": "ad"}, section_details: {"no": {hadithnumber_first, hadithnumber_last, arabicnumber_first, arabicnumber_last}} },
  hadiths: [ { hadithnumber, arabicnumber?, text, grades: [{name, grade}], reference: {book, hadith} } ] }
```
- `grades[].name` dereceyi veren âlimi, `grades[].grade` dereceyi tutar.
- `hadithnumber` ondalıklı olabilir (ör. Buhârî'de 402.2).
- Bölüm adları yalnızca İngilizce. Türkçe baskıda da adlar İngilizce geliyor.

## Kitap bazında sayılar
| Kitap | Hadis | Boş tur metni | Boş ara metni | Ondalıklı no | Âlimler |
|---|---|---|---|---|---|
| bukhari | 7589 | 68 | 9 | 26 | — (derece yok) |
| muslim | 7563 | 183 | 203 | 0 | — (derece yok); 344 kayıtta `arabicnumber` yok |
| abudawud | 5274 | 8 | 2 | 0 | Al-Albani, Muhammad Muhyi Al-Din Abdul Hamid, Shuaib Al Arnaut, Zubair Ali Zai |
| tirmidhi | 3998 | 229 | 74 | 42 | Ahmad Muhammad Shakir, Al-Albani, Zubair Ali Zai, Bashar Awad Maarouf |
| nasai | 5765 | **5136** | 86 | 7 | Abu Ghuddah, Al-Albani, Zubair Ali Zai |
| ibnmajah | 4343 | 24 | 5 | 2 | Al-Albani, Muhammad Fouad Abd al-Baqi, Shuaib Al Arnaut, Zubair Ali Zai |
| malik | 1858 | 300 | 29 | 0 | Salim al-Hilali |

- Üç baskının hadis numaraları her kitapta birebir aynı. Numarası eşleşmeyen kayıt yok.
- Dereceler ve bölümler üç baskıda da aynı.
- Derece metinleri serbest metin. Ebû Dâvûd'da 1641 farklı derece metni var, diğer kitaplarda 21-36 arası.
