# bonsai 🪴

**Lightweight Git worktrees, shared caches, mobile simulators, and unified accessibility UI automation for parallel AI coding sessions.**

Zero external dependencies (pure Bash + Python 3 stdlib + native Git, Xcode, and Android SDK tools). Designed to work seamlessly with **Claude Code Desktop**, **Claude Code CLI**, **VS Code**, and any other coding agent—**without requiring Claude Code hooks**.

---

## Why Bonsai?

Running multiple AI coding sessions in parallel on mobile & multi-stack repos hits the same walls:
- **Disk & build bloat:** Every fresh Git worktree re-fetches SPM/Gradle dependencies and duplicates gigabytes of build artifacts.
- **Heavy simulators/emulators:** Booting 3 full Xcode Simulators or Android Studio AVDs melts laptop RAM.
- **Org policies:** Many teams disable Claude Code hooks for security, breaking hook-based worktree setup.
- **Fragmented QA drivers:** iOS and Android UI automation normally require completely different tools and agent prompts.

**Bonsai** keeps your worktrees trimmed, fast, and isolated across **iOS, Android, and Backend**.

---

## Features

- **Core vs. Adapter (`bonsai.yaml`):** Inspired by `orca.dev`. Keep stack-specific lifecycle scripts (`setup`, `archive`, `freeze`, `gc`) inside each repository.
- **Claude Code Desktop compatible:** Installs a standard Git `post-checkout` hook + `.worktreeinclude` support so checking **Worktree** in Claude Code Desktop automatically bootstraps shared caches—zero Claude Code hooks required.
- **Safe & Emergency Disk Cleanup:**
  - `bonsai worktree archive <name>` — safety check blocks accidental deletion of uncommitted work; runs `scripts.archive`.
  - `bonsai worktree freeze <name>` — drops local build folders (`DerivedData`, `.build`, `app/build`, `dist`) to reclaim gigabytes immediately while keeping source code untouched.
  - `bonsai gc` — sweeps merged & clean worktrees and cleans stale simulator runtimes.
- **Proactive Disk Guard:** Warns before creating a new worktree if free disk space drops below `disk_min_gb`.
- **Unified Lightweight Simulator/Emulator (`bonsai sim`):**
  - **iOS:** Fast `xcrun simctl clone` + headless boot or optional local Swift viewer (`install-viewer`, zero Gatekeeper friction).
  - **Android:** 1 base AVD launched in parallel via `-read-only -no-audio -no-boot-anim -no-window`, automatic port isolation (`5554`, `5556`...), custom display size/DPI (`wm size` / `wm density`), and animations disabled.
- **Unified Accessibility UI Driver (`bonsai ui`):**
  - Outputs identical compact `@e1, @e2...` refs for both **Android (`adb uiautomator`)** and **iOS (`xcrun simctl` + pluggable internal driver)** so QA agents use one shared prompt across both mobile platforms.

---

## Quick Start

```bash
# 1. Clone and install symlink to ~/.local/bin/bonsai
git clone https://github.com/andiasrafil/bonsai.git
cd bonsai
./install.sh

# 2. Initialize inside any git repo (auto-detects ios / android / backend)
cd /path/to/your-repo
bonsai init
bonsai doctor

# 3. Create a parallel worktree (or just check "Worktree" in Claude Code Desktop!)
bonsai worktree create feat-login

# 4. Inspect active worktrees, dirty/clean state, merged status & disk size
bonsai worktree list

# 5. Reclaim disk space without deleting in-progress code
bonsai worktree freeze feat-login

# 6. Archive when merged (or run `bonsai gc` to sweep all merged worktrees)
bonsai worktree archive feat-login --delete-branch
bonsai gc
```

---

## Configuration (`bonsai.yaml`)

Generated automatically by `bonsai init`:

```yaml
platform: ios        # ios | android | backend
disk_min_gb: 25

scripts:
  setup: ./scripts/bonsai-setup.sh
  archive: ./scripts/bonsai-archive.sh
  freeze: ./scripts/bonsai-freeze.sh
  gc: ./scripts/bonsai-gc.sh
```

Every lifecycle script receives:
- `BONSAI_WORKTREE_PATH` — absolute path to the worktree
- `BONSAI_ROOT_PATH` — absolute path to the main checkout
- `BONSAI_WORKSPACE_NAME` — workspace / branch name

---

## Lightweight Simulator & Unified UI Driver

```bash
# Auto-reads platform from bonsai.yaml
bonsai sim start feat-login --headless
bonsai sim list
bonsai sim stop feat-login
bonsai sim clean

# Unified @e1 accessibility snapshot & actions (Android & iOS)
bonsai ui devices
bonsai ui snapshot --target emulator-5554 --interactive
bonsai ui type "user@example.com" --ref @e1 --target emulator-5554
bonsai ui tap @e2 --target emulator-5554
bonsai ui swipe up --target emulator-5554
bonsai ui screenshot /tmp/screen.png --target emulator-5554
```

For iOS UI automation, `bonsai ui` uses the built-in zero-dependency **mini XCTest driver** ([`drivers/ios-xctest`](drivers/ios-xctest)) by default (`http://127.0.0.1:8765`). You can switch to your own custom driver (e.g. an internal MIT-based AXe CLI) at any time via `--driver /path/to/driver` or `BONSAI_IOS_UI_DRIVER`.

---

## Examples

- [`examples/ios-swiftpm`](examples/ios-swiftpm) — Minimal SwiftPM app with shared SPM cache, `freeze`, and headless iOS simulator setup
- [`examples/android-gradle`](examples/android-gradle) — Android Gradle config with `local.properties` via `.worktreeinclude` and lightweight `-read-only` emulator + custom display size/DPI
- [`examples/backend-node`](examples/backend-node) — Node.js backend service with `.env` propagation and VS Code worktree workflow

---

## Running End-to-End Tests

```bash
./tests/run-all.sh      # Run all stacks (iOS, Android, Backend)

# Or run individually:
./tests/e2e-ios.sh      # iOS (real Swift build/test + sim + ui + freeze + gc)
./tests/e2e-android.sh  # Android (Gradle + emulator + freeze + gc)
./tests/e2e-backend.sh  # Backend (Node.js + VS Code worktree + freeze + gc)
```

## License

MIT
