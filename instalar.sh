#!/usr/bin/env bash
# Roda uma vez: prepara o Python e monta a interface React.
set -e
cd "$(dirname "$0")"
command -v npm >/dev/null || { echo "Falta o Node: sudo apt install nodejs npm"; exit 1; }

# Usa o ambiente virtual que já roda o Jarvis; se não houver, cria um aqui.
PY=""
for f in $(find "$HOME" -name pyvenv.cfg -not -path "*/node_modules/*" 2>/dev/null); do
  p="${f%pyvenv.cfg}bin/python"
  if "$p" -c "import openai" 2>/dev/null; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  python3 -m venv --system-site-packages .venv
  PY="$PWD/.venv/bin/python"
fi
echo "Usando $PY"
"$PY" -m pip install "pywebview[qt]" openai ollama
"$PY" -m pip install openwakeword --no-deps
"$PY" -m pip install onnxruntime tqdm scipy scikit-learn requests numpy
"$PY" -c "import openwakeword.utils as u; u.download_models(['hey_jarvis'])"
echo "$PY" > .python
(cd interface && npm install && npm run build)
echo "Pronto. Abra com: ./iniciar.sh"
