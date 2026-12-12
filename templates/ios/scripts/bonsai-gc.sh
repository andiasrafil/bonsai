#!/usr/bin/env bash
set -euo pipefail

echo "[ios:gc] Running iOS garbage collection..."

if command -v xcrun >/dev/null 2>&1; then
  xcrun simctl delete unavailable 2>/dev/null || true
fi

echo "[ios:gc] Done."
