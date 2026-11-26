ARG BUILD_FROM=python:3.12-slim
FROM ${BUILD_FROM}

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY run.py .
COPY backend ./backend
COPY frontend ./frontend
COPY data/ha_entities_summary.json ./data/ha_entities_summary.json

EXPOSE 8124

CMD ["python3", "run.py"]
