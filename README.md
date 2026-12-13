# bonsai 🪴

[![CI](https://github.com/andiasrafil/bonsai/actions/workflows/ci.yml/badge.svg)](https://github.com/andiasrafil/bonsai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Lightweight Git worktrees, shared caches, and parallel workspace management — zero dependencies, works with any editor or coding agent.**

Pure Bash + Python 3 standard library. No third-party packages, no editor plugins, no custom agent hooks required.

---

## Why Bonsai?

Working on multiple branches or parallel coding sessions hits the same friction:
- **Disk & build bloat:** Every fresh Git worktree re-downloads dependencies and duplicates gigabytes of build artifacts.
- **Manual ceremony:** Setting up env files, shared caches, and cleaning up stale worktrees gets messy fast.
- **Tool lock-in:** Relying on editor- or agent-specific hooks breaks across teams and security policies.

**Bonsai** solves this at the Git layer using a repo-level `bonsai.yaml`, standard `.worktreeinclude`, and a Git `post-checkout` hook—so any workflow (`git worktree add`, terminal, IDE, or coding agent) gets fast, isolated, trimmed workspaces automatically.

---

## What You Get at a Glance

```mermaid
flowchart LR
    Dev["Any Editor / Terminal / AI Agent"] --> WT["New Worktree\n(bonsai or git worktree add)"]
    WT --> Hook["Git post-checkout Hook\n+ bonsai.yaml + .worktreeinclude"]
    Hook --> W1["Worktree A\nfeat-login"]
    Hook --> W2["Worktree B\nfix-checkout"]
    Hook --> W3["Worktree C\nrefactor-api"]
    Cache[("Shared Local Cache\nSPM / Gradle / Deps")] -. symlink .-> W1
    Cache -. symlink .-> W2
    Cache -. symlink .-> W3
    W1 & W2 & W3 --> Clean["Lifecycle Controls\nfreeze · archive · gc"]
    W1 & W2 -. optional .-> Mobile["Mobile Add-ons\nbonsai sim (slim) · bonsai ui (@e1)"]
```

| Area | Without Bonsai | With Bonsai |
| :--- | :--- | :--- |
| **Parallel Worktrees** | Manual setup, missing `.env` / local configs, duplicated caches | Auto-bootstrapped via Git `post-checkout` hook + `.worktreeinclude` |
| **Tool & Policy Lock-in** | Relies on editor plugins or custom agent hooks (often blocked by org policy) | 100% standard Git + Bash/Python stdlib — works with any editor or agent |
| **Disk Space Recovery** | Delete entire worktree or hunt down `DerivedData` / `build/` manually | `bonsai worktree freeze` drops build artifacts (e.g. `112 MB -> 52 KB`) while keeping uncommitted code |
| **Cleanup Safety** | Risk deleting uncommitted work or leaving stale worktrees behind | `archive` blocks dirty worktrees; `gc` sweeps merged branches safely |
| **Mobile Simulators *(optional)*** | Heavy stock simulators (~4–7 GB RAM each) & duplicated 8–10 GB AVDs | `bonsai sim slim` cuts iOS RAM by ~45–60% (dynamic Core Allowlist) & shares 1 `-read-only` Android AVD |
| **Mobile UI QA *(optional)*** | Different tools & prompts for iOS vs. Android | Unified `@e1, @e2...` accessibility driver (`adb` + built-in XCTest, swappable via `--driver`) |
| **AI Agent Onboarding** | Re-explain worktree & testing commands every session | `./install.sh` auto-installs `SKILL.md` so coding agents know `bonsai` out of the box |

### Measured Benchmarks (Apple Silicon macOS, APFS)

| Benchmark | Before (Plain / Stock) | After (`bonsai`) | Result |
| :--- | :--- | :--- | :--- |
| **Clone 500 MB Cache (250 files)** | `cp -R`: `304.7 ms`, `+500 MB` disk | `bonsai cache clone` (APFS CoW): `63.8 ms`, `0.0 MB` extra disk, 100% isolated | **4.8x faster, -100% extra disk** |
| **Parallel Swift Build (Worktree #2)** | Cold build: `8.9–9.4 s` | Warm build via `post-checkout` shared cache: `2.5–2.6 s` | **~3.5x faster (-72%)** |
| **Emergency Disk Recovery (`freeze`)** | Manual cleanup / delete worktree | `112 MB -> 52 KB` (uncommitted source code untouched) | **-99.95% worktree size** |
| **iOS Simulator RAM (`phys_footprint`)** | Stock iOS 27.2 (`iPhone Duo`): `7.85 GB`, `205` procs | `bonsai sim slim` (Core Allowlist): `3.09 GB`, `134` procs | **-4.76 GB RAM (-60.6%)** |
| **Android Emulator (`-read-only` + `slim`)** | Stock AVD: `359` procs, `8–10 GB` disk per AVD | `304` procs, 1 shared `-read-only` base AVD, animations disabled | **-15.3% procs, ~16–20 GB disk saved (3x parallel)** |

---

## Features

- **Stack-Agnostic Lifecycle (`bonsai.yaml`):** Define `setup`, `archive`, `freeze`, and `gc` scripts inside your repo. Works with any language or monorepo.
- **Universal Auto-Bootstrap & APFS Copy-on-Write:** Installs a standard Git `post-checkout` hook + `.worktreeinclude` using macOS APFS CoW (`cp -Rc`, 0 extra disk blocks) and provides `bonsai cache clone <src> <dest>` for instant isolated cache cloning (`Pods`, `node_modules`, `.build`, `target`).
- **Safe & Emergency Disk Cleanup:**
  - `bonsai worktree freeze <name>` — drop local build caches to reclaim gigabytes immediately while keeping uncommitted source code untouched.
  - `bonsai worktree archive <name>` — safety check prevents deleting dirty worktrees unless `--force` is passed.
  - `bonsai gc` — sweep merged & clean worktrees and run repo garbage collection.
- **Proactive Disk Guard:** Warns before creating a new worktree if free disk space is below `disk_min_gb`.
- **Minimal Defaults, Fully Customizable:** Override priority: `CLI flags` > `Env vars` > `bonsai.local.yaml` *(personal, gitignored)* > `bonsai.yaml` *(team)* > `Built-in defaults`.
- **Optional Built-in Mobile Add-ons (`sim` & `ui`):** Lightweight parallel simulator/emulator management, daemon/package slimming, and a unified `@e1` accessibility UI driver.

---

## Quick Start

```bash
# 1. Clone and install CLI + AI agent skill (~/.local/bin/bonsai, ~/.claude/skills/bonsai, ~/.agents/skills/bonsai)
git clone https://github.com/andiasrafil/bonsai.git
cd bonsai
./install.sh     # pass --no-skill to install CLI only

# 2. Initialize inside any git repo (universal default or optional --preset)
cd /path/to/your-repo
bonsai init
bonsai doctor

# 3. Create a parallel worktree (slash-safe: feat/login -> folder feat-login)
bonsai worktree create feat/login

# 4. Inspect active worktrees, dirty/clean state, merged status, isolated port & disk size
bonsai worktree list

# 5. Run a command inside a worktree (with BONSAI_PORT auto-exported) or jump into it
bonsai worktree run feat/login -- npm test
eval "$(bonsai shell-init)"   # add once to ~/.zshrc to enable `bonsai switch`
bonsai switch feat/login

# 6. Reclaim disk space without touching in-progress code
bonsai worktree freeze feat/login

# 7. Archive when merged (or sweep all merged worktrees)
bonsai worktree archive feat/login --delete-branch
bonsai gc
```

---

## Configuration (`bonsai.yaml` & `bonsai.local.yaml`)

```yaml
# Minimal stack-agnostic config (generated by `bonsai init`)
disk_min_gb: 20

scripts:
  setup: ./scripts/bonsai-setup.sh
  archive: ./scripts/bonsai-archive.sh
  freeze: ./scripts/bonsai-freeze.sh
  gc: ./scripts/bonsai-gc.sh

# Optional overrides (put personal overrides in `bonsai.local.yaml`):
# worktree_dir: ../custom-worktrees
# base_branch: develop
# branch_prefix: feat/
# port_base: 4100              # Base port for deterministic per-worktree BONSAI_PORT
```

Every lifecycle script (and `bonsai worktree run`) receives:
- `BONSAI_WORKTREE_PATH` — absolute path to the worktree
- `BONSAI_ROOT_PATH` — absolute path to the main checkout
- `BONSAI_WORKSPACE_NAME` — workspace name
- `BONSAI_PORT` — deterministic isolated port per worktree (great for dev servers, Metro, or parallel XCTest)

---

## Optional Add-ons: Mobile `sim` & `ui`

For teams working on mobile apps, `bonsai` also includes zero-dependency simulator/emulator and accessibility UI automation modules:

```bash
# Run parallel lightweight simulators/emulators per workspace (or side-by-side)
bonsai sim start feat-login --platform ios --headless --slim
bonsai sim start feat-login --platform android --headless --slim
bonsai sim slim groups
bonsai sim slim on feat-login --keep photos,maps
bonsai sim list
bonsai sim stop feat-login
bonsai sim clean

# Unified @e1 accessibility snapshot & actions
bonsai ui devices
bonsai ui snapshot --target <target> --interactive
bonsai ui type "hello" --ref @e1 --target <target>
bonsai ui tap @e2 --target <target>
bonsai ui swipe up --target <target>
bonsai ui screenshot /tmp/screen.png --target <target>
```

The UI driver works out of the box (built-in `adb` + built-in mini XCTest driver in [`drivers/ios-xctest`](drivers/ios-xctest)) and can be swapped anytime via `--driver`, env var, or `ui:` in `bonsai.yaml`.

---

## Examples, Agent Docs & Tests

- [`examples/`](examples) — Starter setups across mobile and backend repositories
- [`skills/bonsai/SKILL.md`](skills/bonsai/SKILL.md) — Built-in agent skill (installed automatically by `./install.sh`)
- [`llms.txt`](llms.txt) — Machine-readable summary for AI agents and search crawlers
- `./tests/run-all.sh` — Full end-to-end test suite

## When to Use Bonsai

Reach for `bonsai` when you need:
- **Parallel Git worktrees with shared caches** (SPM, Gradle, dependencies, `.env`) and zero manual setup per branch
- **Org-policy-safe auto-bootstrap** using standard Git `post-checkout` hooks + `.worktreeinclude` instead of editor/agent hooks
- **Instant disk space recovery** (`freeze` drops `DerivedData`/`.build`/`app/build`/`dist` without losing uncommitted edits)
- **Lightweight parallel mobile simulators/emulators** (`sim slim` cuts iOS RAM via dynamic Core Allowlist & runs `-read-only` Android AVDs)
- **One `@e1` accessibility UI automation CLI** across Android (`adb`) and iOS (built-in XCTest or swappable `--driver`)

## License

MIT
