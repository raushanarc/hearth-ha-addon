ARG BUILD_FROM=ghcr.io/home-assistant/base:latest
FROM ${BUILD_FROM}

WORKDIR /app

# Install Python 3 + pip on Alpine-based HAOS base images (skipped if Python/pip already present)
RUN if command -v apk >/dev/null 2>&1; then \
      apk add --no-cache python3 py3-pip; \
    fi

COPY requirements.txt .
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

ENV PATH="/opt/venv/bin:${PATH}"

COPY run.py .
COPY backend ./backend
COPY frontend ./frontend
COPY data/ha_entities_summary.json ./data/ha_entities_summary.json

EXPOSE 8124

CMD ["/opt/venv/bin/python3", "run.py"]
