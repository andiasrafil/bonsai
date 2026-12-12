#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BONSAI_ROOT="$(cd -P "$SCRIPT_DIR/.." && pwd)"
export PATH="$BONSAI_ROOT/bin:$PATH"

TMP_DIR="$(mktemp -d /tmp/bonsai-e2e-android.XXXXXX)"
trap 'rm -rf "$TMP_DIR" /tmp/bonsai-ui-emulator-5554.json' EXIT

echo "================================================================"
echo "  bonsai E2E TEST — ANDROID STACK"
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

echo "--- [1/6] bonsai init (auto-detect android) + bonsai doctor ---"
bonsai init
grep -q "platform: android" bonsai.yaml
test -f .worktreeinclude
git add bonsai.yaml .worktreeinclude scripts/
git commit -q -m "chore: add bonsai android config"
bonsai doctor

echo "--- [2/6] Worktree #1 via bonsai + verify local.properties & .env ---"
bonsai worktree create feat-checkout
AWT1="$TMP_DIR/SampleAndroid-worktrees/feat-checkout"
test -f "$AWT1/local.properties"
test -f "$AWT1/.env"
test -f "$AWT1/.bonsai-bootstrapped"

echo "--- [3/6] Worktree #2 simulating Claude Code Desktop (raw git worktree add) ---"
AWT2="$TMP_DIR/SampleAndroid-desktop-wt"
git worktree add -q -b feat-profile "$AWT2" main
test -f "$AWT2/local.properties"
test -f "$AWT2/.env"
test -f "$AWT2/.bonsai-bootstrapped"
echo "✓ post-checkout hook auto-bootstrapped Android Claude Code Desktop worktree!"

echo "--- [4/6] bonsai sim auto-reads platform & sim: overrides from bonsai.local.yaml ---"
cat > "$AND_DIR/bonsai.local.yaml" <<'YAML'
sim:
  avd: custom_pixel_api35
  headless: true
  memory: 3072
  cores: 4
  display_size: 720x1280
  display_dpi: 320
YAML
SIM_OUT="$(cd "$AWT1" && bonsai sim start feat-checkout --slim --slim-keep maps --dry-run)"
echo "$SIM_OUT"
echo "$SIM_OUT" | grep -q -- "-avd custom_pixel_api35"
echo "$SIM_OUT" | grep -q -- "-memory 3072"
echo "$SIM_OUT" | grep -q -- "-no-window"
echo "$SIM_OUT" | grep -q -- "wm size 720x1280"
echo "$SIM_OUT" | grep -q -- "Slimming Android emulator"
bonsai sim slim on emulator-5554 --keep maps,photos --dry-run | grep -q "Slimming Android emulator"
bonsai sim slim off emulator-5554 --dry-run | grep -q "Restoring Android emulator"
rm -f "$AND_DIR/bonsai.local.yaml"
echo "✓ bonsai.local.yaml sim: overrides + Android slimming verified!"

echo "--- [5/6] bonsai worktree freeze drops app/build, keeps Kotlin source ---"
mkdir -p "$AWT1/app/build/outputs/apk"
dd if=/dev/zero of="$AWT1/app/build/outputs/apk/app-debug.apk" bs=1024 count=2048 2>/dev/null
echo "// edited" >> "$AWT1/app/src/main/java/com/example/MainActivity.kt"
bonsai worktree freeze feat-checkout
test ! -d "$AWT1/app/build"
grep -q "// edited" "$AWT1/app/src/main/java/com/example/MainActivity.kt"
echo "✓ Android app/build reclaimed, edited MainActivity.kt preserved!"

echo "--- [6/6] Dirty archive guard -> commit -> archive + gc ---"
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
