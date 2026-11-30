# ---- Kinti · IA vendedora: Node + el SDK de agentes de Claude en /opt/ia (lo llama crm/vendedora.py con el token
# de la suscripción, CLAUDE_CODE_OAUTH_TOKEN). El binario de Node de Debian 12 corre en la base de python:3.12-slim.
FROM node:22-bookworm-slim AS ia
WORKDIR /opt/ia
COPY ia_agente/package.json ia_agente/package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY ia_agente/agente.mjs ./

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY --from=ia /usr/local/bin/node /usr/local/bin/node
COPY --from=ia /opt/ia /opt/ia
# Si Node o el SDK no cargan, la construcción falla y el CI/CD deja la versión anterior en línea
RUN node --version && cd /opt/ia && node --input-type=module -e "await import('@anthropic-ai/claude-agent-sdk'); console.log('SDK de agentes OK')"
COPY . .
# Los modelos (Fase 3 y Fase 4) se entrenan al construir la imagen (datos simulados con semilla fija = siempre el mismo resultado)
RUN python -m ia.ml.entrenar && python -m ia.ml.avanzados && python manage.py collectstatic --noinput
RUN useradd --create-home sirac && chown -R sirac /app
USER sirac
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud', timeout=4)"
# La demo ya no se carga sola al arrancar (29-nov-2026: SIRAC se usa con chats reales). Para volver a cargarla a mano:
#   docker compose exec backend python manage.py crm_demo
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --threads 4 --timeout 90 --access-logfile -"]
