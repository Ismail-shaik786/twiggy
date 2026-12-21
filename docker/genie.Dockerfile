FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY genie_agent/requirements.txt ./genie_agent/requirements.txt
RUN pip install --no-cache-dir -r genie_agent/requirements.txt

COPY genie_agent ./genie_agent

EXPOSE 8002

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 \
  CMD curl -f http://localhost:8002/health || exit 1

CMD ["gunicorn", "-w", "1", "--threads", "8", "-b", "0.0.0.0:8002", "--timeout", "120", "genie_agent.server:app"]
