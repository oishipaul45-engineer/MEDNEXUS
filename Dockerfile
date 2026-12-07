FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    PORT=8080

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./

RUN python -m app.data_engine.cli --preset demo --seed 42 --validate

RUN python -m app.modules.predictive_stockout.cli --mode demo --seed 42

COPY --from=frontend-build /build/dist /app/web

COPY deploy.py /app/deploy.py

RUN groupadd --system mednexus && useradd --system --gid mednexus --home-dir /app mednexus && chown -R mednexus:mednexus /app

USER mednexus

EXPOSE 8080

CMD ["sh", "-c", "uvicorn deploy:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
