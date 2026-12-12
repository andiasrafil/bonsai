#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${BONSAI_INSTALL_DIR:-$HOME/.local/bin}"

mkdir -p "$TARGET_DIR"
chmod +x "$SCRIPT_DIR/bin/bonsai"
ln -sf "$SCRIPT_DIR/bin/bonsai" "$TARGET_DIR/bonsai"

echo "✓ Installed bonsai -> $TARGET_DIR/bonsai"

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
