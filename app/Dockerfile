# Bitnet salonu 3B: statik sayfalar + salt okunur NetBox proxy'si (tek konteyner, yalnızca Python stdlib)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app

# Yalnızca servis edilen dosyalar kopyalanır; veri, CFD, .env imaja girmez
COPY --chown=app:app netbox_server.py ./
COPY --chown=app:app pages/ ./pages/
COPY --chown=app:app twin3d/ ./twin3d/

USER app
EXPOSE 8100

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8100/twin3d/', timeout=4).status == 200 else 1)"

CMD ["python", "netbox_server.py", "--bind", "0.0.0.0", "--port", "8100"]
