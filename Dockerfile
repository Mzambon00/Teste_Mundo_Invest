# ── Stage 1: dependências ─────────────────────────────────────────────────────
FROM python:3.11-slim AS deps

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# ── Stage 2: imagem final enxuta ──────────────────────────────────────────────
FROM python:3.11-slim AS final

# Usuário não-root por segurança
RUN addgroup --system app && adduser --system --ingroup app app

WORKDIR /app

COPY --from=deps /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

COPY src/ src/
COPY alembic/ alembic/
COPY alembic.ini .

USER app

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
