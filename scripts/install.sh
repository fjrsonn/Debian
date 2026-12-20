#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_DIR="$DATA_HOME/fjr/app"
BIN_DIR="$HOME/.local/bin"

if ! command -v apt-get >/dev/null 2>&1; then
  echo "Este instalador requer Debian/Ubuntu com apt-get." >&2
  exit 1
fi
if ! command -v tmux >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1 || ! command -v ip >/dev/null 2>&1 || ! command -v ss >/dev/null 2>&1 || ! command -v podman >/dev/null 2>&1; then
  echo "Instalando dependencias base (tmux, Python 3, ferramentas de rede e Podman)..."
  sudo apt-get update
  sudo apt-get install -y tmux python3 iproute2 procps podman
fi

mkdir -p "$APP_DIR/src" "$APP_DIR/layouts" "$CONFIG_HOME/fjr" "$DATA_HOME/fjr/history" "$DATA_HOME/fjr/workspaces" "$BIN_DIR"
cp -a "$SOURCE_DIR/src/fjr" "$APP_DIR/src/"
cp -a "$SOURCE_DIR/layouts/." "$APP_DIR/layouts/"
cp "$SOURCE_DIR/.env.example" "$APP_DIR/.env.example"
if [[ ! -f "$CONFIG_HOME/fjr/.env" ]]; then
  install -m 600 "$SOURCE_DIR/.env.example" "$CONFIG_HOME/fjr/.env"
fi
cat > "$BIN_DIR/FJR" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$APP_DIR/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m fjr.cli "\$@"
EOF
chmod +x "$BIN_DIR/FJR"
cat > "$BIN_DIR/fjr" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$APP_DIR/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m fjr.cli "\$@"
EOF
chmod +x "$BIN_DIR/fjr"
PROFILE="$HOME/.profile"
touch "$PROFILE"
if ! grep -Fq '.local/bin' "$PROFILE"; then
  printf '\n# FJR Lab command launcher\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$PROFILE"
fi
echo "FJR instalado. Execute: $BIN_DIR/FJR"
echo "O PATH foi preparado em ~/.profile; abra uma nova sessao de terminal para usar FJR pelo nome."
