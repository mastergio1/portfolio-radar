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
# graphify — grafo de conocimiento del codebase para asistentes IA.
#   https://github.com/safishamsi/graphify  (paquete PyPI: graphifyy; CLI: graphify)
# Instala el skill /graphify en ~/.claude/skills/ en cada sesion web. Todo local,
# sin API key. Se envuelve en '|| echo' para que un fallo aqui no rompa la sesion.
echo "[session-start] Instalando skill graphify..."
python3 -m pip install --quiet graphifyy && graphify install --platform claude \
  || echo "[session-start] graphify no instalado (opcional; el resto funciona igual)"
# Para construir/actualizar el grafo, en la sesion escribe:  /graphify .
# ---------------------------------------------------------------------------

echo "[session-start] Listo. Deps instaladas; PYTHONPATH=. configurado."
