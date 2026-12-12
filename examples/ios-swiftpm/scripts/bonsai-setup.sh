#!/usr/bin/env bash
set -euo pipefail

# Provided automatically by bonsai:
#   BONSAI_WORKTREE_PATH   - absolute path of this worktree
#   BONSAI_ROOT_PATH       - absolute path of main repository checkout
#   BONSAI_WORKSPACE_NAME  - workspace / branch name

REPO_NAME="$(basename "${BONSAI_ROOT_PATH:-$(pwd)}")"
SHARED_CACHE_ROOT="${BONSAI_IOS_CACHE_DIR:-$HOME/.cache/bonsai/ios/$REPO_NAME}"

mkdir -p "$SHARED_CACHE_ROOT/spm" "$SHARED_CACHE_ROOT/build-cache"

echo "[ios:setup] Workspace: ${BONSAI_WORKSPACE_NAME:-unknown}"
echo "[ios:setup] Linking shared SPM & build cache -> $SHARED_CACHE_ROOT"

# Example: share SwiftPM source packages & cache across worktrees
if [ ! -e "$BONSAI_WORKTREE_PATH/.spm-cache" ]; then
  ln -s "$SHARED_CACHE_ROOT/spm" "$BONSAI_WORKTREE_PATH/.spm-cache"
fi

# Customize below for your repo's Xcode/Tuist/SPM flags:
# e.g., copy/symlink local .xcconfig or point DerivedData/SourcePackages to $SHARED_CACHE_ROOT
echo "[ios:setup] Done."
