# Radar de Cartera — imagen de la web app (motor + Flask servido por gunicorn).
# El nucleo se calcula con numpy/pandas/scipy; la web es una capa fina encima.
FROM python:3.12-slim

# No escribir .pyc y salida sin buffer (logs en vivo en el contenedor).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

WORKDIR /app

# Instalar dependencias primero (capa cacheable): solo se reconstruye si cambian.
COPY requirements.txt requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

# Copiar el codigo de la aplicacion.
COPY radar_cartera ./radar_cartera
COPY examples ./examples

# Usuario sin privilegios (no correr como root dentro del contenedor).
# /data es el punto de montaje del volumen para el SQLite (historial/usuarios);
# se crea con dueño 'radar' para que el volumen nombrado herede esa propiedad.
RUN useradd --create-home --uid 10001 radar \
    && mkdir -p /data && chown -R radar:radar /app /data
USER radar
ENV RADAR_DB=/data/radar.db

EXPOSE 8000

# Health check contra el endpoint liviano /salud (solo comillas simples adentro:
# sin escapes fragiles en la forma shell del HEALTHCHECK).
HEALTHCHECK --interval=30s --timeout=4s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/salud').read()" || exit 1

# gunicorn sirve la app factory. 2 workers x 4 hilos: suficiente para trabajo
# CPU-bound corto (el analisis dura decimas de segundo). Ajustable por ENV.
# 'sh -c' para expandir $PORT en tiempo de ejecucion (PaaS suele inyectarlo).
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT} --workers ${WEB_WORKERS:-2} --threads ${WEB_THREADS:-4} --timeout ${WEB_TIMEOUT:-60} 'radar_cartera.webapp:crear_app()'"]
