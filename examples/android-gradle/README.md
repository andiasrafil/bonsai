# Android (Gradle) Example

Minimal Android Gradle setup showing how `bonsai` handles parallel worktrees, `local.properties` copying via `.worktreeinclude`, `freeze` (`app/build`), and lightweight `-read-only` emulators with custom display size/DPI.

## Try it

```bash
cp -R examples/android-gradle /tmp/demo-android
cd /tmp/demo-android
git init -b main && git add -A && git commit -m "initial"

# Install git post-checkout hook
bonsai init

# Create a parallel worktree
bonsai worktree create feat-checkout

# Start a lightweight headless emulator from 1 shared base AVD (auto-reads platform: android)
cd ../demo-android-worktrees/feat-checkout
bonsai sim start feat-checkout \
  --avd bonsai_base_api35 \
  --headless \
  --memory 2048 \
  --cores 2 \
  --display-size 720x1280 \
  --display-dpi 320

# Inspect UI accessibility tree with @e1 refs (zero external dependencies)
bonsai ui snapshot --target emulator-5554 --interactive
```
