#!/usr/bin/env bash
# ==============================================================================
# Validação automatizada do frontend React/Vite (Issues #48 e #59)
# - Valida infra/azure/staticwebapp.config.json
# - Ativa automaticamente install, lint, typecheck, test e build assim que
#   frontend/package.json for entregue por R5
# - Use REQUIRE_FRONTEND=1 em pipelines de CD para falhar se package.json faltar
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
FRONTEND_DIR="${REPO_ROOT}/frontend"
SWA_CONFIG="${REPO_ROOT}/infra/azure/staticwebapp.config.json"
REQUIRE_FRONTEND="${REQUIRE_FRONTEND:-0}"
VITE_API_BASE_URL="${VITE_API_BASE_URL:-http://127.0.0.1:8000}"

echo "=== 1. Validando configuração Azure Static Web Apps ==="
if [[ ! -f "${SWA_CONFIG}" ]]; then
  echo "[ERRO] Arquivo não encontrado: ${SWA_CONFIG}" >&2
  exit 1
fi
python3 -m json.tool "${SWA_CONFIG}" >/dev/null
echo "  [OK] infra/azure/staticwebapp.config.json válido."

echo "=== 2. Verificando presença de frontend/package.json ==="
if [[ ! -f "${FRONTEND_DIR}/package.json" ]]; then
  if [[ "${REQUIRE_FRONTEND}" == "1" ]]; then
    echo "[ERRO] frontend/package.json não encontrado (REQUIRE_FRONTEND=1)." >&2
    exit 1
  fi
  echo "  [INFO] frontend/package.json ainda não entregue por R5; etapas Node/Vite aguardando entrega."
  exit 0
fi

cd "${FRONTEND_DIR}"

has_npm_script() {
  local script_name="$1"
  node -e '
    const pkg = require("./package.json");
    const ok = Boolean(pkg.scripts && pkg.scripts[process.argv[1]]);
    process.exit(ok ? 0 : 1);
  ' "${script_name}"
}

echo "=== 3. Instalando dependências do frontend ==="
if [[ -f "${FRONTEND_DIR}/package-lock.json" ]]; then
  npm ci
else
  npm install
fi

if has_npm_script "lint"; then
  echo "=== 4. Executando lint do frontend ==="
  npm run lint
else
  echo "  [INFO] Script 'lint' não definido em frontend/package.json; ignorado."
fi

if has_npm_script "typecheck"; then
  echo "=== 5. Executando typecheck do frontend ==="
  npm run typecheck
else
  echo "  [INFO] Script 'typecheck' não definido em frontend/package.json; ignorado."
fi

if has_npm_script "test"; then
  echo "=== 6. Executando testes do frontend ==="
  CI=true npm test -- --run || CI=true npm test
else
  echo "  [INFO] Script 'test' não definido em frontend/package.json; ignorado."
fi

echo "=== 7. Executando build de produção (VITE_API_BASE_URL=${VITE_API_BASE_URL}) ==="
VITE_API_BASE_URL="${VITE_API_BASE_URL}" npm run build

if [[ ! -f "${FRONTEND_DIR}/dist/index.html" ]]; then
  echo "[ERRO] Build concluído sem gerar frontend/dist/index.html." >&2
  exit 1
fi

echo "[SUCESSO] Validação e build do frontend concluídos."
