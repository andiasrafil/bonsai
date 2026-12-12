#!/usr/bin/env bash
set -euo pipefail

echo "[ios:freeze] Reclaiming local build space for ${BONSAI_WORKSPACE_NAME:-unknown}..."

# Drop heavy local build folders while keeping source code untouched
rm -rf "${BONSAI_WORKTREE_PATH:?}/.build" \
       "${BONSAI_WORKTREE_PATH:?}/DerivedData"

echo "[ios:freeze] Done."
