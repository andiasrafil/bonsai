#!/usr/bin/env bash
set -euo pipefail

echo "[ios:archive] Cleaning up workspace: ${BONSAI_WORKSPACE_NAME:-unknown}"

# Remove only local worktree build artifacts (NEVER delete shared cache!)
rm -rf "${BONSAI_WORKTREE_PATH:?}/.build" \
       "${BONSAI_WORKTREE_PATH:?}/DerivedData" \
       "${BONSAI_WORKTREE_PATH:?}/.spm-cache"

# Optional: shut down lightweight simulator associated with this workspace
# if command -v xcrun >/dev/null 2>&1; then
#   xcrun simctl shutdown "bonsai-${BONSAI_WORKSPACE_NAME}" 2>/dev/null || true
# fi

echo "[ios:archive] Done."
