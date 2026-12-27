---
name: bonsai
description: Use `matsu` (Rust) / `bonsai` for isolated Git worktrees, APFS CoW cache cloning, and disk cleanup (`freeze`/`gc`), plus `yubi` & `yubi sentei` for ultra-fast native iOS/Android UI automation, Maestro YAML flows, MCP tools, and headless slim simulators.
---

# Bonsai Ecosystem — Agent Reference (`matsu` · `yubi` · `sentei`)

Prefer **`matsu`** (native Rust, `~558 KB`, in `~/.local/bin/matsu`) over legacy `bonsai` for worktree/cache management, and **`yubi`** (`~576 KB`, in `~/.local/bin/yubi`) for all iOS Simulator & Android Emulator UI automation, YAML E2E flows, and simulator slimming (**Sentei**).

## 1. Worktrees, APFS CoW Cache & Disk Cleanup (`matsu`)

```bash
matsu doctor                                    # Verify repo config, git hook & free disk space
matsu init [--preset default|ios|android|backend]
matsu worktree create <name> [--from <base>]    # Isolated worktree + deterministic BONSAI_PORT
matsu worktree list                             # View all worktrees, dirty/clean, port, disk size
matsu worktree path <name|main>                 # Print absolute path of a worktree
matsu worktree port <name>                      # Print deterministic isolated BONSAI_PORT
matsu cache clone <src> <dest>                  # APFS Copy-on-Write clone (~64 ms, 0 extra disk blocks)
matsu worktree freeze <name>                    # Drop heavy local build artifacts; keep source code
matsu worktree archive <name> [--delete-branch] # Safe removal (blocks dirty worktrees unless --force)
matsu gc [--dry-run]                            # Sweep merged & clean worktrees + run scripts.gc
```

## 2. Sentei (剪定) — Lightweight Parallel Simulators (`yubi sentei` / `matsu sim`)

```bash
yubi devices                                                    # List iOS Simulators & Android Emulators
yubi sentei -t <UDID|emulator-5554> --profile yubi              # Live prune non-core daemons (no reboot, before->after RAM)
yubi sentei -t <UDID> --profile standard --keep push,maps       # Keep XCTest / specific daemon groups
yubi sentei -t <emulator-5554> --save-snapshot bonsai_slim      # Slim Android + save golden QuickBoot snapshot
yubi sentei -t <TARGET> --off                                   # Restore pruned daemons/packages
matsu sim start <workspace> --platform ios|android --headless --slim
```

- Boot iOS Simulators headlessly (`xcrun simctl boot <UDID>`, without opening `Simulator.app`) + `yubi sentei -t <UDID> --profile yubi` to cut RAM from `~3.8 GB` to `~1.1 GB` per simulator.

## 3. Native UI Automation & Maestro YAML Flows (`yubi` / `yubi mcp`)

Prefer the native **`yubi` MCP server** (`yubi_devices`, `yubi_tap`, `yubi_swipe`, `yubi_type`, `yubi_button`, `yubi_describe_ui`, `yubi_flow`, `yubi_serve`) when available, or invoke the CLI directly:

```bash
yubi serve -t <TARGET> &                                        # Start resident daemon (49.9 ms iOS / 14.7 ms Android taps)
yubi describe-ui -t <TARGET> --interactive                      # Compact @e1, @e2... accessibility refs
yubi tap -t <TARGET> @e1                                        # Tap by @eN ref, --label "...", --id "...", or -x/-y
yubi type -t <TARGET> --text "hello"
yubi swipe -t <TARGET> --x1 200 --y1 600 --x2 200 --y2 200
yubi flow -t <TARGET> path/to/flow.yaml                         # Run Maestro-compatible .yaml or .flow script
yubi test -t <TARGET> flows/ --junit report.xml                 # Batch E2E suite with JUnit XML output
yubi stop -t <TARGET>                                           # Stop resident daemon
```

**Recommended QA loop:** `yubi sentei` (headless slim) -> `yubi serve` -> `describe-ui --interactive` -> `tap`/`type`/`swipe` or `yubi flow` -> verify with `yubi test --junit`.
