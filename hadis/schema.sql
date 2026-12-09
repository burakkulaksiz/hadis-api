-- Hadis API şeması. Kaynak metinler (text) hiçbir zaman değiştirilmez;
-- arama için türetilmiş alanlar (*_normalized, grade_category) ayrı tutulur.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);

-- Veri sağlayıcı: fawazahmed0, hadeethenc, sunnah.com, openiti ...
CREATE TABLE IF NOT EXISTS sources (
  id          INTEGER PRIMARY KEY,
  code        TEXT NOT NULL UNIQUE,
  name        TEXT NOT NULL,
  url         TEXT,
  license     TEXT,
  notes       TEXT
);

-- Bir kaynağın belirli bir baskısı + sürümü (ör. fawazahmed0 / tur-bukhari / @1).
CREATE TABLE IF NOT EXISTS editions (
  id             INTEGER PRIMARY KEY,
  source_id      INTEGER NOT NULL REFERENCES sources(id),
  code           TEXT NOT NULL,          -- kaynaktaki baskı adı: tur-bukhari
  collection_id  INTEGER REFERENCES collections(id),
  language       TEXT NOT NULL,          -- ISO 639-1: ar, tr, en
  kind           TEXT NOT NULL,          -- original | original_plain | translation | commentary
  author         TEXT,
  version        TEXT NOT NULL,          -- kaynağın sürümü (ör. "1" = @1 dalı, HadeethEnc sürüm no)
  url            TEXT,
  content_sha256 TEXT,                   -- indirilen ham dosyanın özeti
  fetched_at     TEXT,
  metadata_json  TEXT,                   -- editions.json'daki ham kayıt
  UNIQUE (source_id, code)
);

-- Kitap: bukhari, muslim ... (ileride musned-ahmad, fath-al-bari vb.)
CREATE TABLE IF NOT EXISTS collections (
  id        INTEGER PRIMARY KEY,
  slug      TEXT NOT NULL UNIQUE,
  name_tr   TEXT,
  name_en   TEXT,
  name_ar   TEXT,
  kind      TEXT NOT NULL DEFAULT 'hadith',  -- hadith | commentary
  -- Koleksiyon düzeyinde kabul (ör. Sahîhayn = sahih). Hadis bazında derece DEĞİLDİR;
  -- grades tablosuna yazılmaz. Dayanağı collection_grade_basis'te tutulur.
  collection_grade        TEXT,
  collection_grade_basis  TEXT
);

-- Bölüm (kitâb/bâb). Numaralandırma kaynağa bağlıdır.
CREATE TABLE IF NOT EXISTS sections (
  id             INTEGER PRIMARY KEY,
  collection_id  INTEGER NOT NULL REFERENCES collections(id),
  source_id      INTEGER NOT NULL REFERENCES sources(id),
  number         TEXT NOT NULL,
  sort_key       REAL NOT NULL,
  name_en        TEXT,
  name_tr        TEXT,
  name_ar        TEXT,
  first_number   REAL,
  last_number    REAL,
  details_json   TEXT,
  parent_id      INTEGER REFERENCES sections(id),   -- konu ağacı (Câmiu'l-Usûl: harf > kitap > bâb > fasıl ...)
  level          INTEGER,
  name_tr_source TEXT,                              -- name_tr nereden: kaynak | proje çevirisi
  UNIQUE (collection_id, source_id, number)
);

-- (hadiths tablosundan sonra tanımlanır; bkz. section_members)
-- Bir koleksiyondaki tek bir rivayet (metinden bağımsız soyut kayıt).
CREATE TABLE IF NOT EXISTS hadiths (
  id             INTEGER PRIMARY KEY,
  collection_id  INTEGER NOT NULL REFERENCES collections(id),
  section_id     INTEGER REFERENCES sections(id),
  sort_key       REAL NOT NULL,
  attributes_json TEXT               -- kaynağa özgü ek bilgiler (ör. Humeydî kategorisi)
);
CREATE INDEX IF NOT EXISTS ix_hadiths_coll ON hadiths(collection_id, sort_key);
CREATE INDEX IF NOT EXISTS ix_hadiths_section ON hadiths(section_id, sort_key);

-- Konu üyeliği (bir hadis birden çok konuda olabilir; ör. HadeethEnc kategorileri)
CREATE TABLE IF NOT EXISTS section_members (
  section_id  INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
  hadith_id   INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  PRIMARY KEY (section_id, hadith_id)
);
CREATE INDEX IF NOT EXISTS ix_members_hadith ON section_members(hadith_id);

-- Birden çok numara sistemi: fawaz.hadithnumber, fawaz.arabicnumber,
-- fawaz.reference, ileride sunnah.com, Abdülbâkî, HadeethEnc id ...
CREATE TABLE IF NOT EXISTS hadith_numbers (
  hadith_id   INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  scheme      TEXT NOT NULL,
  value       TEXT NOT NULL,
  source_id   INTEGER NOT NULL REFERENCES sources(id),
  collection_id INTEGER NOT NULL REFERENCES collections(id),
  PRIMARY KEY (hadith_id, scheme)
);
CREATE INDEX IF NOT EXISTS ix_numbers_lookup ON hadith_numbers(collection_id, scheme, value);

-- Metin katmanları: orijinal, harekesiz, tercüme, şerh (dil + baskı).
CREATE TABLE IF NOT EXISTS hadith_texts (
  id               INTEGER PRIMARY KEY,
  hadith_id        INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  edition_id       INTEGER NOT NULL REFERENCES editions(id),
  language         TEXT NOT NULL,
  kind             TEXT NOT NULL,
  text             TEXT NOT NULL,     -- kaynaktaki metin, olduğu gibi
  text_normalized  TEXT,              -- arama için türetilmiş
  UNIQUE (hadith_id, edition_id)
);
CREATE INDEX IF NOT EXISTS ix_texts_edition ON hadith_texts(edition_id);

CREATE TABLE IF NOT EXISTS scholars (
  id    INTEGER PRIMARY KEY,
  name  TEXT NOT NULL UNIQUE            -- kaynaktaki yazımıyla
);

CREATE TABLE IF NOT EXISTS grades (
  id              INTEGER PRIMARY KEY,
  hadith_id       INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  edition_id      INTEGER NOT NULL REFERENCES editions(id),
  scholar_id      INTEGER NOT NULL REFERENCES scholars(id),
  grade           TEXT NOT NULL,      -- kaynaktaki derece metni, olduğu gibi
  grade_category  TEXT NOT NULL,      -- türetilmiş: sahih|hasen|zayif|mevzu|diger
  position        INTEGER NOT NULL,
  UNIQUE (hadith_id, edition_id, position)
);
CREATE INDEX IF NOT EXISTS ix_grades_cat ON grades(grade_category, hadith_id);

-- Gelecek: aynı hadisin farklı koleksiyonlardaki rivayetlerini bağlama.
CREATE TABLE IF NOT EXISTS hadith_links (
  hadith_id_a  INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  hadith_id_b  INTEGER NOT NULL REFERENCES hadiths(id) ON DELETE CASCADE,
  relation     TEXT NOT NULL,          -- same_hadith | shahid | mutaba | commentary_of ...
  source_id    INTEGER REFERENCES sources(id),
  note         TEXT,
  PRIMARY KEY (hadith_id_a, hadith_id_b, relation)
);
CREATE INDEX IF NOT EXISTS ix_links_b ON hadith_links(hadith_id_b, relation);

-- Import sırasında bulunan eksik/eşleşmeyen kayıtlar.
CREATE TABLE IF NOT EXISTS import_issues (
  id          INTEGER PRIMARY KEY,
  edition_id  INTEGER NOT NULL REFERENCES editions(id),
  number      TEXT,
  issue       TEXT NOT NULL,           -- empty_text | missing_in_edition | grade_mismatch ...
  detail      TEXT
);
CREATE INDEX IF NOT EXISTS ix_issues_ed ON import_issues(edition_id);

-- Tam metin arama (external content -> hadith_texts.text_normalized).
CREATE VIRTUAL TABLE IF NOT EXISTS texts_fts USING fts5(
  text_normalized,
  content='hadith_texts', content_rowid='id',
  tokenize='unicode61 remove_diacritics 0'
);
