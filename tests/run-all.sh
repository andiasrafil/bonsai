#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/e2e-ios.sh"
echo ""
"$SCRIPT_DIR/e2e-android.sh"
echo ""
"$SCRIPT_DIR/e2e-backend.sh"
echo ""
echo "================================================================"
echo "  ✓✓✓ ALL STACKS (iOS, Android, Backend) PASSED! ✓✓✓"
echo "================================================================"
