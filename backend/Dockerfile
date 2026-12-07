FROM python:3.12-slim

ARG INSTALL_PLAYWRIGHT=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt requirements-browser.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN if [ "$INSTALL_PLAYWRIGHT" = "true" ]; then \
      apt-get update && \
      apt-get install -y --no-install-recommends libatomic1 && \
      rm -rf /var/lib/apt/lists/* && \
      pip install --no-cache-dir -r requirements-browser.txt && \
      playwright install chromium --with-deps && \
      rm -rf /var/lib/apt/lists/*; \
    fi

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
