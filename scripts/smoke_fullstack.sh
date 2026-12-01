#!/usr/bin/env bash
# ==============================================================================
# Smoke test integrado Fullstack (Frontend + Backend — Issues #48 e #59)
# - Valida a API FastAPI (scripts/smoke_backend.sh)
# - Quando frontend/dist/index.html existir, sobe servidor estático efêmero e
#   valida entrega HTTP 200 do bundle HTML + integração com a API
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
FRONTEND_DIST="${REPO_ROOT}/frontend/dist"
API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000}"
FRONTEND_PORT="${FRONTEND_PORT:-14173}"
FRONTEND_PID=""

cleanup() {
  if [[ -n "${FRONTEND_PID}" ]] && kill -0 "${FRONTEND_PID}" 2>/dev/null; then
    kill "${FRONTEND_PID}" 2>/dev/null || true
    wait "${FRONTEND_PID}" 2>/dev/null || true
  fi
}
trap cleanup EXIT

echo "=== 1. Validando backend em ${API_BASE_URL} ==="
API_BASE_URL="${API_BASE_URL}" bash "${SCRIPT_DIR}/smoke_backend.sh"

echo "=== 2. Validando bundle estático do frontend (frontend/dist) ==="
if [[ ! -f "${FRONTEND_DIST}/index.html" ]]; then
  echo "  [INFO] frontend/dist/index.html não encontrado (frontend ainda pendente de R5); smoke do backend validado."
  exit 0
fi

python3 -m http.server "${FRONTEND_PORT}" --bind 127.0.0.1 --directory "${FRONTEND_DIST}" >/tmp/berkanan_frontend_smoke.log 2>&1 &
FRONTEND_PID=$!

for _ in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

HTML_BODY="$(curl -fsS "http://127.0.0.1:${FRONTEND_PORT}/")"
if ! grep -qiE "<!doctype html|<html" <<< "${HTML_BODY}"; then
  echo "[ERRO] Resposta de http://127.0.0.1:${FRONTEND_PORT}/ não parece HTML válido." >&2
  exit 1
fi

echo "  [OK] Frontend servido em http://127.0.0.1:${FRONTEND_PORT}/ retornou HTML válido (HTTP 200)."
echo "[SUCESSO] Smoke test fullstack (frontend + backend) concluído."
