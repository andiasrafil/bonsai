#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BONSAI_ROOT="$(cd -P "$SCRIPT_DIR/.." && pwd)"
export PATH="$BONSAI_ROOT/bin:$PATH"

TMP_DIR="$(mktemp -d /tmp/bonsai-e2e-backend.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "================================================================"
echo "  bonsai E2E TEST — BACKEND STACK"
echo "================================================================"

BE_DIR="$TMP_DIR/SampleBackend"
mkdir -p "$BE_DIR/src"
cd "$BE_DIR"
git init -q -b main
git config user.email "e2e@bonsai.local"
git config user.name "bonsai-e2e"

echo '{"name": "sample-backend", "version": "1.0.0"}' > package.json
echo 'console.log("server ok");' > src/index.js
echo 'DATABASE_URL=postgres://localhost:5432/dev' > .env
printf ".env\ndist/\nnode_modules/\n" > .gitignore

git add package.json src/ .gitignore
git commit -q -m "feat: initial backend service"

echo "--- [1/5] bonsai init --preset backend + bonsai doctor ---"
bonsai init --preset backend
test -f bonsai.yaml
test -f .worktreeinclude
git add bonsai.yaml .worktreeinclude scripts/
git commit -q -m "chore: add bonsai backend config"
bonsai doctor

echo "--- [2/5] Worktree #1 via bonsai (slash-safe feat/auth-api) + Worktree #2 simulating VS Code ---"
bonsai worktree create feat/auth-api
BWT1="$TMP_DIR/SampleBackend-worktrees/feat-auth-api"
test -f "$BWT1/.env"
test -f "$BWT1/.bonsai-bootstrapped"

BWT2="$TMP_DIR/SampleBackend-vscode-wt"
git worktree add -q -b feat-healthcheck "$BWT2" main
test -f "$BWT2/.env"
test -f "$BWT2/.bonsai-bootstrapped"
echo "✓ post-checkout hook auto-bootstrapped Backend worktree!"

echo "--- [2b/5] Verify BONSAI_PORT, worktree path, worktree run, and shell-init ---"
PORT1="$(bonsai worktree port feat/auth-api)"
PORT2="$(bonsai worktree port SampleBackend-vscode-wt)"
test -n "$PORT1" && test -n "$PORT2" && [ "$PORT1" != "$PORT2" ]
RESOLVED_PATH="$(bonsai worktree path feat/auth-api)"
[ "$RESOLVED_PATH" = "$BWT1" ] || [ "$RESOLVED_PATH" = "/private$BWT1" ]
RUN_OUT="$(bonsai worktree run feat/auth-api -- bash -c 'echo "$BONSAI_WORKSPACE_NAME:$BONSAI_PORT"')"
[ "$RUN_OUT" = "feat-auth-api:$PORT1" ]
bonsai shell-init | grep -q "bonsai()"
echo "✓ BONSAI_PORT ($PORT1 vs $PORT2), worktree path, worktree run, and shell-init verified!"

echo "--- [3/5] bonsai sim requires --platform when sim.platform is not set (stack-agnostic) ---"
if (cd "$BWT1" && bonsai sim start feat-auth-api --dry-run 2>/dev/null); then
  echo "✗ FAIL: should require --platform when sim.platform is unset"
  exit 1
else
  echo "✓ Stack-agnostic: bonsai sim cleanly requires --platform when not configured"
fi
# And multiplatform repos can explicitly run both --platform ios and --platform android in the same worktree!
(cd "$BWT1" && bonsai sim start feat-auth-api --platform ios --dry-run >/dev/null)
(cd "$BWT1" && bonsai sim start feat-auth-api --platform android --dry-run >/dev/null)
echo "✓ Multiplatform support: same worktree can target both iOS and Android!"

echo "--- [4/5] bonsai worktree freeze drops dist/, keeps src/index.js ---"
mkdir -p "$BWT1/dist"
dd if=/dev/zero of="$BWT1/dist/bundle.js" bs=1024 count=1024 2>/dev/null
echo "// route added" >> "$BWT1/src/index.js"
bonsai worktree freeze feat/auth-api
test ! -d "$BWT1/dist"
grep -q "// route added" "$BWT1/src/index.js"
echo "✓ Backend dist/ reclaimed, edited src/index.js preserved!"

echo "--- [5/5] Dirty archive guard -> commit -> archive + gc ---"
if bonsai worktree archive feat/auth-api 2>/dev/null; then
  echo "✗ FAIL: should block dirty Backend worktree"
  exit 1
else
  echo "✓ Refused dirty Backend archive"
fi
git -C "$BWT1" add src/index.js
git -C "$BWT1" commit -q -m "feat: add route"
git -C "$BE_DIR" merge -q --no-ff feat/auth-api -m "Merge feat/auth-api"
bonsai worktree archive feat/auth-api --delete-branch
bonsai gc
test ! -d "$BWT1" && test ! -d "$BWT2"
bonsai worktree list
echo "✓✓ BACKEND E2E PASSED!"
