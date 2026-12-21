FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY dataset ./dataset
COPY scripts ./scripts

WORKDIR /app/backend
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=5 \
  CMD curl -f http://localhost:8000/health || exit 1

CMD ["sh", "-c", "FLASK_APP=run.py flask db upgrade --directory migrations && python ../scripts/seed_database.py --env production && exec gunicorn -w 2 --threads 4 -b 0.0.0.0:8000 run:app"]
