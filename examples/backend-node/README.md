# Backend (Node.js) Example

Minimal backend service showing how `bonsai` gives VS Code / terminal backend devs isolated parallel worktrees with automatic `.env` propagation and `freeze` / `gc` cleanup.

## Try it

```bash
cp -R examples/backend-node /tmp/demo-backend
cd /tmp/demo-backend
git init -b main && git add -A && git commit -m "initial"

# Install git post-checkout hook
bonsai init

# Spin up a parallel worktree and open in VS Code
bonsai worktree create feat-auth --open code

# Reclaim dist/ build artifacts when needed
bonsai worktree freeze feat-auth

# Sweep merged worktrees
bonsai gc
```
