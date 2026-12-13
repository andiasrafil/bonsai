---
name: bonsai
description: Use the `bonsai` CLI to manage isolated Git worktrees, shared caches, disk cleanup (`freeze`/`gc`), lightweight parallel iOS/Android simulators (`bonsai sim` & `bonsai sim slim`), and unified `@e1` accessibility UI automation (`bonsai ui`).
---

# bonsai — Agent Reference

Use `bonsai` whenever working with parallel Git worktrees, reclaiming local build storage, managing lightweight iOS/Android simulators, or driving mobile UI tests via accessibility snapshots.

## 1. Worktrees & Shared Cache

```bash
bonsai doctor                                    # Verify repo config, git hook & free disk space
bonsai init [--preset default|ios|android|backend]
bonsai worktree create <name> [--from <base>]    # Slash-safe (feat/login -> folder feat-login)
bonsai worktree list                             # View all worktrees, dirty/clean, merged, port, disk size
bonsai worktree path <name|main>                 # Print absolute path of a worktree
bonsai worktree port <name>                      # Print deterministic isolated BONSAI_PORT for a worktree
bonsai worktree run <name> -- <cmd...>           # Run any command inside a worktree with BONSAI_PORT exported
bonsai switch <name|main>                        # Auto-cd into worktree (requires `eval "$(bonsai shell-init)"`)
bonsai cache bootstrap                           # Fallback if .bonsai-bootstrapped is missing
bonsai cache clone <src> <dest>                  # APFS Copy-on-Write clone (0 extra disk blocks on macOS)
bonsai worktree freeze <name>                    # Drop heavy local build artifacts; keep source code
bonsai worktree archive <name> [--delete-branch] # Safe removal (blocks dirty worktrees unless --force)
bonsai gc [--dry-run]                            # Sweep merged & clean worktrees + run scripts.gc
```

- Before building in a linked worktree, if `.bonsai-bootstrapped` is missing, run `bonsai cache bootstrap`.
- Configuration precedence: `CLI flags` > `Env vars` > `bonsai.local.yaml` (gitignored) > `bonsai.yaml` > built-in defaults.

## 2. Lightweight Parallel Simulators / Emulators (`bonsai sim`)

```bash
bonsai sim start <workspace> --platform ios --headless --slim
bonsai sim start <workspace> --platform android --headless --slim
bonsai sim list
bonsai sim stop <workspace> [--platform ios|android]
bonsai sim clean
```

- Multiplatform repos (Flutter, React Native, KMP) can run both `--platform ios` and `--platform android` in the same workspace.
- For sharded QA on a single task, use distinct workspace slot names (e.g. `feat-checkout-s1`, `feat-checkout-s2`).
- Customize slimming when a test needs specific OS services:
  ```bash
  bonsai sim slim groups                         # List iOS & Android slim groups
  bonsai sim slim on <target> --keep photos,maps # Keep specific groups or exact daemon labels
  bonsai sim slim off <target>                   # Restore to stock
  ```

## 3. Unified Accessibility UI Driver (`bonsai ui`)

Use the same compact `@e1, @e2...` workflow on both Android (`adb`) and iOS (built-in mini XCTest driver or `--driver` / `BONSAI_IOS_UI_DRIVER`):

```bash
bonsai ui devices
bonsai ui snapshot --target <udid|emulator-5554> --interactive
bonsai ui type "user@example.com" --ref @e1 --target <target>
bonsai ui tap @e2 --target <target>
bonsai ui swipe up --target <target>
bonsai ui screenshot /tmp/step.png --target <target>
bonsai ui open-url "myapp://route" --target <target>
```

**Recommended QA loop:** `snapshot --interactive` -> inspect `@eN` refs -> perform `tap`/`type`/`swipe` -> re-run `snapshot` to verify state -> capture `screenshot` as evidence.
