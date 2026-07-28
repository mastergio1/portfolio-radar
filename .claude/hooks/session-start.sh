#!/bin/bash
# SessionStart hook para Radar de Cartera (Claude Code en la web).
# Deja el entorno listo para correr las pruebas y usar el LLM opcional.
# Idempotente y no interactivo. Corre de forma sincrona (espera a terminar).
set -euo pipefail

# Solo en el entorno remoto (Claude Code on the web); en local no hace nada.
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}"

echo "[session-start] Instalando dependencias del nucleo cuantitativo..."
python3 -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
python3 -m pip install --quiet numpy pandas scipy pytest

# Opcional: narrativa por LLM (Fase 5). Sin esto, la app usa el narrador por plantillas.
python3 -m pip install --quiet anthropic || echo "[session-start] anthropic no instalado (narrativa por plantillas)"

# Para poder importar el paquete sin instalarlo.
echo 'export PYTHONPATH="."' >> "$CLAUDE_ENV_FILE"

# ---------------------------------------------------------------------------
# graphify (opcional) — grafo de conocimiento del codebase para asistentes IA.
# PENDIENTE: pegar el comando de instalacion oficial del README de graphify.
#   https://graphify.net/  ·  https://github.com/safishamsi/graphify
# Cuando se conozca el comando exacto, descomentar y ajustar. Ejemplo del patron
# habitual de un skill de Claude Code (NO confirmado — reemplazar por el real):
#
#   if ! command -v graphify >/dev/null 2>&1; then
#     echo "[session-start] Instalando graphify..."
#     # <comando de instalacion oficial aqui>
#   fi
#   graphify build .   # construir/actualizar el grafo del proyecto
#
# Se deja desactivado a proposito: no ejecutamos comandos de terceros sin
# verificar el paso oficial, para no dejar un hook roto o inseguro.
# ---------------------------------------------------------------------------

echo "[session-start] Listo. Deps instaladas; PYTHONPATH=. configurado."
