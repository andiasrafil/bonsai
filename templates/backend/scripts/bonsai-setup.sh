#!/usr/bin/env bash
set -euo pipefail

echo "[backend:setup] Workspace: ${BONSAI_WORKSPACE_NAME:-unknown}"

# Copy .env from main checkout if present
if [ -f "$BONSAI_ROOT_PATH/.env" ] && [ ! -f "$BONSAI_WORKTREE_PATH/.env" ]; then
  cp "$BONSAI_ROOT_PATH/.env" "$BONSAI_WORKTREE_PATH/.env"
  echo "[backend:setup] Copied .env from main repo"
fi

echo "[backend:setup] Done."
