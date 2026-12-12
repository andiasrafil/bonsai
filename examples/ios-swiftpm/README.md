# iOS (SwiftPM) Example

Minimal Swift package showing how `bonsai` manages parallel worktrees, shared SPM caches, `freeze`, and `bonsai sim` / `bonsai ui`.

## Try it

```bash
# Copy this folder to a fresh git repo (e.g. /tmp/demo-ios)
cp -R examples/ios-swiftpm /tmp/demo-ios
cd /tmp/demo-ios
git init -b main && git add -A && git commit -m "initial"

# Install git post-checkout hook (so Claude Code Desktop worktrees auto-bootstrap too)
bonsai init

# Create a parallel worktree & run Swift tests
bonsai worktree create feat-decrement
cd ../demo-ios-worktrees/feat-decrement
swift test

# Reclaim .build space without touching your code
bonsai worktree freeze feat-decrement

# Start a headless lightweight iOS simulator for QA
bonsai sim start feat-decrement --device "iPhone 16" --headless
```
