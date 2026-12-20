#!/usr/bin/env bash
set -euo pipefail
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_HOME/fjr/app"
if [[ ! -x "$HOME/.local/bin/FJR" ]]; then
  echo "FJR nao instalado. Execute scripts/install.sh primeiro." >&2
  exit 1
fi
mkdir -p "$APP_DIR/src" "$APP_DIR/layouts"
cp -a "$SOURCE_DIR/src/fjr" "$APP_DIR/src/"
cp -a "$SOURCE_DIR/layouts/." "$APP_DIR/layouts/"
cp "$SOURCE_DIR/.env.example" "$APP_DIR/.env.example"
if ! command -v podman >/dev/null 2>&1; then
  echo "Aviso: o perfil Kali requer Podman. Instale com: sudo apt-get install podman"
fi
echo "FJR atualizado a partir de: $SOURCE_DIR"
echo "As configuracoes e historicos pessoais foram preservados."
