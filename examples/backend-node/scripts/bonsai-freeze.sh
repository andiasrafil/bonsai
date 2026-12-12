#!/usr/bin/env bash
set -euo pipefail

echo "[backend:freeze] Dropping local build artifacts for ${BONSAI_WORKSPACE_NAME:-unknown}..."
rm -rf "${BONSAI_WORKTREE_PATH:?}/dist" "${BONSAI_WORKTREE_PATH:?}/target"
echo "[backend:freeze] Done."
