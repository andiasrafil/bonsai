#!/usr/bin/env bash
set -euo pipefail

echo "[android:setup] Workspace: ${BONSAI_WORKSPACE_NAME:-unknown}"

# Reuse local.properties from main checkout if present
if [ -f "$BONSAI_ROOT_PATH/local.properties" ] && [ ! -f "$BONSAI_WORKTREE_PATH/local.properties" ]; then
  cp "$BONSAI_ROOT_PATH/local.properties" "$BONSAI_WORKTREE_PATH/local.properties"
  echo "[android:setup] Copied local.properties from main repo"
fi

echo "[android:setup] Done (Gradle shares ~/.gradle cache automatically)."
