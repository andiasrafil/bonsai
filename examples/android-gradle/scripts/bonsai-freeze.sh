#!/usr/bin/env bash
set -euo pipefail

echo "[android:freeze] Dropping local build outputs for ${BONSAI_WORKSPACE_NAME:-unknown}..."
rm -rf "${BONSAI_WORKTREE_PATH:?}/build" "${BONSAI_WORKTREE_PATH:?}/app/build"
echo "[android:freeze] Done."
