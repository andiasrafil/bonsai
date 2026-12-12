#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BONSAI_ROOT="$(cd -P "$SCRIPT_DIR/.." && pwd)"
export PATH="$BONSAI_ROOT/bin:$PATH"

TMP_DIR="$(mktemp -d /tmp/bonsai-multi-stack.XXXXXX)"
trap 'rm -rf "$TMP_DIR" /tmp/bonsai-ui-emulator-5554.json' EXIT

echo "================================================================"
echo "  PART A: ANDROID STACK E2E TEST"
echo "================================================================"

AND_DIR="$TMP_DIR/SampleAndroid"
mkdir -p "$AND_DIR/app/src/main/java/com/example"
cd "$AND_DIR"
git init -q -b main
git config user.email "e2e@bonsai.local"
git config user.name "bonsai-e2e"

echo 'plugins { id("com.android.application") }' > build.gradle.kts
echo 'rootProject.name = "SampleAndroid"' > settings.gradle.kts
echo 'sdk.dir=/Users/andi/Library/Android/sdk' > local.properties
echo 'API_KEY=dev-android' > .env
printf "local.properties\n.env\n.gradle/\nbuild/\napp/build/\n" > .gitignore
echo 'class MainActivity {}' > app/src/main/java/com/example/MainActivity.kt

git add build.gradle.kts settings.gradle.kts .gitignore app/
git commit -q -m "feat: initial Android app"

echo "--- [A1] bonsai init (auto-detect android) + bonsai doctor ---"
bonsai init
grep -q "^platform: android" bonsai.yaml
test -f .worktreeinclude
git add bonsai.yaml .worktreeinclude scripts/
git commit -q -m "chore: add bonsai android config"
bonsai doctor

echo "--- [A2] Worktree #1 via bonsai + verify local.properties & .env ---"
bonsai worktree create feat-checkout
AWT1="$TMP_DIR/SampleAndroid-worktrees/feat-checkout"
test -f "$AWT1/local.properties"
test -f "$AWT1/.env"
test -f "$AWT1/.bonsai-bootstrapped"

echo "--- [A3] Worktree #2 simulating Claude Code Desktop (raw git worktree add) ---"
AWT2="$TMP_DIR/SampleAndroid-desktop-wt"
git worktree add -q -b feat-profile "$AWT2" main
test -f "$AWT2/local.properties"
test -f "$AWT2/.env"
test -f "$AWT2/.bonsai-bootstrapped"
echo "✓ post-checkout hook auto-bootstrapped Android Claude Code Desktop worktree!"

echo "--- [A4] bonsai sim auto-reads platform: android (no --platform flag!) ---"
(cd "$AWT1" && bonsai sim start feat-checkout --avd bonsai_base_api35 --headless --display-size 720x1280 --display-dpi 320 --dry-run)

echo "--- [A5] bonsai worktree freeze drops app/build, keeps Kotlin source ---"
mkdir -p "$AWT1/app/build/outputs/apk"
dd if=/dev/zero of="$AWT1/app/build/outputs/apk/app-debug.apk" bs=1024 count=2048 2>/dev/null
echo "// edited" >> "$AWT1/app/src/main/java/com/example/MainActivity.kt"
bonsai worktree freeze feat-checkout
test ! -d "$AWT1/app/build"
grep -q "// edited" "$AWT1/app/src/main/java/com/example/MainActivity.kt"
echo "✓ Android app/build reclaimed, edited MainActivity.kt preserved!"

echo "--- [A6] Dirty archive guard -> commit -> archive + gc ---"
if bonsai worktree archive feat-checkout 2>/dev/null; then
  echo "✗ FAIL: should block dirty Android worktree"
  exit 1
else
  echo "✓ Refused dirty Android archive"
fi
git -C "$AWT1" add app/src/main/java/com/example/MainActivity.kt
git -C "$AWT1" commit -q -m "feat: update MainActivity"
git -C "$AND_DIR" merge -q --no-ff feat-checkout -m "Merge feat-checkout"
bonsai worktree archive feat-checkout --delete-branch
bonsai gc
test ! -d "$AWT1" && test ! -d "$AWT2"
bonsai worktree list
echo "✓✓ ANDROID E2E PASSED!"

echo ""
echo "================================================================"
echo "  PART B: BACKEND STACK E2E TEST"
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

echo "--- [B1] bonsai init (auto-detect backend) + bonsai doctor ---"
bonsai init
grep -q "^platform: backend" bonsai.yaml
test -f .worktreeinclude
git add bonsai.yaml .worktreeinclude scripts/
git commit -q -m "chore: add bonsai backend config"
bonsai doctor

echo "--- [B2] Worktree #1 via bonsai + Worktree #2 simulating VS Code / raw git ---"
bonsai worktree create feat-auth-api
BWT1="$TMP_DIR/SampleBackend-worktrees/feat-auth-api"
test -f "$BWT1/.env"
test -f "$BWT1/.bonsai-bootstrapped"

BWT2="$TMP_DIR/SampleBackend-vscode-wt"
git worktree add -q -b feat-healthcheck "$BWT2" main
test -f "$BWT2/.env"
test -f "$BWT2/.bonsai-bootstrapped"
echo "✓ post-checkout hook auto-bootstrapped Backend worktree!"

echo "--- [B3] bonsai sim gracefully skips for platform: backend ---"
(cd "$BWT1" && bonsai sim start feat-auth-api)

echo "--- [B4] bonsai worktree freeze drops dist/, keeps src/index.js ---"
mkdir -p "$BWT1/dist"
dd if=/dev/zero of="$BWT1/dist/bundle.js" bs=1024 count=1024 2>/dev/null
echo "// route added" >> "$BWT1/src/index.js"
bonsai worktree freeze feat-auth-api
test ! -d "$BWT1/dist"
grep -q "// route added" "$BWT1/src/index.js"
echo "✓ Backend dist/ reclaimed, edited src/index.js preserved!"

echo "--- [B5] Dirty archive guard -> commit -> archive + gc ---"
if bonsai worktree archive feat-auth-api 2>/dev/null; then
  echo "✗ FAIL: should block dirty Backend worktree"
  exit 1
else
  echo "✓ Refused dirty Backend archive"
fi
git -C "$BWT1" add src/index.js
git -C "$BWT1" commit -q -m "feat: add route"
git -C "$BE_DIR" merge -q --no-ff feat-auth-api -m "Merge feat-auth-api"
bonsai worktree archive feat-auth-api --delete-branch
bonsai gc
test ! -d "$BWT1" && test ! -d "$BWT2"
bonsai worktree list
echo "✓✓ BACKEND E2E PASSED!"

echo ""
echo "✓✓✓ ALL ANDROID + BACKEND E2E CHECKS PASSED! ✓✓✓"
