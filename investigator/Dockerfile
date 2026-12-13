FROM python:3.12.16-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY scripts/alert_receiver.py /app/alert_receiver.py

USER 10001:10001
EXPOSE 9000
HEALTHCHECK --interval=10s --timeout=2s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/healthz', timeout=1)"]
CMD ["python", "/app/alert_receiver.py", "--host", "0.0.0.0", "--port", "9000"]
