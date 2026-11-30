#!/usr/bin/env bash
# Conecta Kinti · IA vendedora (Claude) en el VPS de SIRAC: guarda el token de la suscripción de Claude en /opt/sirac/.env
# y reinicia el backend. Lo corre Luis; el token nunca se escribe en el repo ni se muestra en pantalla.
#
#   Desde la PC de Luis, copiando el MISMO token que ya usa ELIA (VPS de eless-ai):
#     ssh root@76.13.236.17 "grep '^CLAUDE_CODE_OAUTH_TOKEN=' /opt/eless-ai/.env" \
#       | ssh -i ~/.ssh/sirac_vps root@2.25.216.93 "bash /opt/sirac/scripts/poner-token-ia.sh --desde-stdin"
#
#   O pegándolo a mano (no se ve al escribir):
#     ssh -i ~/.ssh/sirac_vps root@2.25.216.93 "bash /opt/sirac/scripts/poner-token-ia.sh"
#
# Acepta el token de la suscripción (sk-ant-oat…, va como CLAUDE_CODE_OAUTH_TOKEN) o una llave de API
# (sk-ant-api…, va como ANTHROPIC_API_KEY).
set -euo pipefail
DIR=/opt/sirac
ENV_FILE="$DIR/.env"

if [[ "${1:-}" == "--desde-stdin" ]]; then
  read -r LINEA || true
else
  read -r -s -p "Pega el token de Claude (no se ve al escribir) y presiona Enter: " LINEA; echo
fi
VALOR="${LINEA#*=}"           # acepta «CLAVE=valor» o solo el valor
VALOR="${VALOR//[$'\r\n\t ']/}"
VALOR="${VALOR%\"}"; VALOR="${VALOR#\"}"
case "$VALOR" in
  sk-ant-oat*) CLAVE=CLAUDE_CODE_OAUTH_TOKEN ;;
  sk-ant-api*) CLAVE=ANTHROPIC_API_KEY ;;
  *) echo "Eso no parece un token de Claude (debe empezar con sk-ant-oat o sk-ant-api). No se cambió nada." >&2; exit 1 ;;
esac

cp "$ENV_FILE" "$ENV_FILE.respaldo-$(date +%Y%m%d-%H%M%S)"
chmod 600 "$ENV_FILE".respaldo-*
grep -v -E '^(CLAUDE_CODE_OAUTH_TOKEN|ANTHROPIC_API_KEY)=' "$ENV_FILE" > "$ENV_FILE.nuevo" || true
printf '%s=%s\n' "$CLAVE" "$VALOR" >> "$ENV_FILE.nuevo"
chmod 600 "$ENV_FILE.nuevo"
chown --reference="$ENV_FILE" "$ENV_FILE.nuevo" 2>/dev/null || true
mv "$ENV_FILE.nuevo" "$ENV_FILE"
echo "Guardado como $CLAVE (${#VALOR} caracteres; respaldo del .env junto al original)."

cd "$DIR"
docker compose up -d --no-deps backend >/dev/null
echo "Backend reiniciado. Esperando que responda…"
for _ in $(seq 1 30); do
  if curl -fsS -m 5 https://sirac.dbltech.tech/api/salud 2>/dev/null | grep -q '"configurada": true'; then
    echo "Listo: Kinti · IA vendedora conectada (mira «ia_vendedora» en https://sirac.dbltech.tech/api/salud)."
    exit 0
  fi
  sleep 3
done
echo "El backend arrancó, pero /api/salud todavía no muestra la IA configurada. Revisa con: docker compose logs backend --tail 50" >&2
exit 1
