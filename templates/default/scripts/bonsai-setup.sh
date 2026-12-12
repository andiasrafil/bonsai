#!/usr/bin/env bash
set -euo pipefail

# Provided automatically by bonsai:
#   BONSAI_WORKTREE_PATH   - absolute path of this worktree
#   BONSAI_ROOT_PATH       - absolute path of main repository checkout
#   BONSAI_WORKSPACE_NAME  - workspace name

echo "[bonsai:setup] Workspace: ${BONSAI_WORKSPACE_NAME:-unknown}"
# Add your shared cache symlinks or dependency setup here.
echo "[bonsai:setup] Done."
