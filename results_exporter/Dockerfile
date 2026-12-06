# Bitnet'in kayıtlı sonuçları: Prometheus metin biçiminde yayın yapan küçük servis
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app *.py ./
COPY --chown=app:app data/ data/
USER app
EXPOSE 8300
CMD ["python", "server.py"]
