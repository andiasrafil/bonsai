#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${BONSAI_INSTALL_DIR:-$HOME/.local/bin}"
INSTALL_SKILL=1

for arg in "$@"; do
  case "$arg" in
    --no-skill) INSTALL_SKILL=0 ;;
  esac
done

mkdir -p "$TARGET_DIR"
chmod +x "$SCRIPT_DIR/bin/bonsai"
ln -sf "$SCRIPT_DIR/bin/bonsai" "$TARGET_DIR/bonsai"

echo "✓ Installed bonsai -> $TARGET_DIR/bonsai"

if [ "$INSTALL_SKILL" -eq 1 ] && [ -d "$SCRIPT_DIR/skills/bonsai" ]; then
  for skill_root in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
    mkdir -p "$skill_root"
    ln -sfn "$SCRIPT_DIR/skills/bonsai" "$skill_root/bonsai"
    echo "✓ Installed AI agent skill -> $skill_root/bonsai"
  done
fi

case ":$PATH:" in
  *":$TARGET_DIR:"*)
    echo "✓ $TARGET_DIR is already in PATH."
    ;;
  *)
    echo ""
    echo "! $TARGET_DIR is not in your PATH yet. Add this to ~/.zshrc:"
    echo "    export PATH=\"$TARGET_DIR:\$PATH\""
    ;;
esac
