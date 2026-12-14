# syntax=docker/dockerfile:1
# Arayüz CSS'i (Tailwind + DaisyUI) derleme aşamasında üretilir; çalışan imajda Node yoktur.
FROM node:22-slim AS css
WORKDIR /web
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then npm config set cafile /run/secrets/ca; fi; npm ci --no-audit --no-fund
COPY hadis/templates ./hadis/templates
COPY hadis/static/src ./hadis/static/src
RUN npx tailwindcss -i hadis/static/src/app.css -o hadis/static/app.css --minify

# Veritabanı imaj içinde üretilir: build sırasında jsDelivr'dan indirilir, içe aktarılır ve doğrulanır.
FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
RUN pip install --no-cache-dir uv==0.11.*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY hadis ./hadis

FROM base AS data
# Import + sayım kontrolü; kontrol başarısızsa build durur.
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi; \
    .venv/bin/python -m hadis.importers.fawaz \
 && .venv/bin/python -m hadis.importers.openiti_tajrid \
 && .venv/bin/python -m hadis.importers.openiti_humaydi \
 && .venv/bin/python -m hadis.importers.takhrij_links \
 && .venv/bin/python -m hadis.importers.openiti_jamiusul \
 && .venv/bin/python -m hadis.importers.hadeethenc \
 && .venv/bin/python -m hadis.importers.link_hadeethenc \
 && .venv/bin/python -m hadis.importers.openiti_bayquniyya \
 && .venv/bin/python -m hadis.importers.risale \
 && .venv/bin/python -m hadis.sunnah \
 && .venv/bin/python -c "import sqlite3; c=sqlite3.connect('data/hadis.db'); c.execute('PRAGMA journal_mode=DELETE'); c.execute('VACUUM'); c.close()"

FROM base
RUN useradd --system --no-create-home app && mkdir -p /data
# Hadis veritabanı root'a ait kalır, app kullanıcısı yalnızca okur.
COPY --from=data /app/data/hadis.db /app/data/hadis.db
COPY --from=css /web/hadis/static/app.css /app/hadis/static/app.css
ENV HADIS_DB=/app/data/hadis.db HADIS_USER_DB=/data/user.db
EXPOSE 8080
# Volume root olarak bağlanır: sahipliği app kullanıcısına verip sunucuyu onunla başlat.
CMD ["sh", "-c", "chown app /data && exec su app -s /bin/sh -c 'exec .venv/bin/uvicorn hadis.api:app --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips \"*\"'"]
