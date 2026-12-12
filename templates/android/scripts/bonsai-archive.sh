#!/usr/bin/env bash
set -euo pipefail

echo "[android:archive] Cleaning local Gradle build dirs for ${BONSAI_WORKSPACE_NAME:-unknown}..."
rm -rf "${BONSAI_WORKTREE_PATH:?}/.gradle" "${BONSAI_WORKTREE_PATH:?}/build" "${BONSAI_WORKTREE_PATH:?}/app/build"
echo "[android:archive] Done."
