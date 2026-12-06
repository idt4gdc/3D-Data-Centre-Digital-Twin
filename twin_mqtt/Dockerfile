# UK salonlarının canlı verisi (MQTT, salt okunur): en son durumu bellekte tutan küçük servis
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app *.py *.json ./
USER app
EXPOSE 8200
CMD ["python", "server.py"]
