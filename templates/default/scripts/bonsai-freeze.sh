#!/usr/bin/env bash
set -euo pipefail

echo "[bonsai:freeze] Reclaiming local build artifacts for ${BONSAI_WORKSPACE_NAME:-unknown}..."
# Example: rm -rf "${BONSAI_WORKTREE_PATH:?}/.build" "${BONSAI_WORKTREE_PATH:?}/dist"
echo "[bonsai:freeze] Done."
