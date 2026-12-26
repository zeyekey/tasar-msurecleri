# Container for running the site online (e.g. Render, Hugging Face Spaces).
# Includes Tesseract with the Turkish language pack so document upload works.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-tur libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-ocr.txt ./
RUN pip install --no-cache-dir -r requirements-ocr.txt

COPY deadline_engine ./deadline_engine
COPY db ./db

# Run as an unprivileged user; nothing is written to disk (database in memory).
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# The host sets $PORT; 0.0.0.0 makes the server reachable through the host's proxy.
CMD ["sh", "-c", "python -m deadline_engine serve --host 0.0.0.0 --port ${PORT:-8000}"]
