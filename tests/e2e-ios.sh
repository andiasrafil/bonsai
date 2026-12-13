#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BONSAI_ROOT="$(cd -P "$SCRIPT_DIR/.." && pwd)"
export PATH="$BONSAI_ROOT/bin:$PATH"

TMP_DIR="$(mktemp -d /tmp/bonsai-full-e2e.XXXXXX)"
trap 'rm -rf "$TMP_DIR" /tmp/bonsai-ui-emulator-5554.json /tmp/bonsai-ui-11111111-2222-3333-4444-555555555555.json' EXIT

export BONSAI_IOS_CACHE_DIR="$TMP_DIR/shared-ios-cache"
mkdir -p "$TMP_DIR/module-cache" "$TMP_DIR/tmp"
export CLANG_MODULE_CACHE_PATH="$TMP_DIR/module-cache"
export TMPDIR="$TMP_DIR/tmp"

echo "================================================================"
echo "  bonsai FULL END-TO-END TEST (Real Swift App + Parallel Worktrees)"
echo "================================================================"

# 1. Create a real, buildable Swift app repo
APP_DIR="$TMP_DIR/CounterApp"
mkdir -p "$APP_DIR/Sources/CounterApp" "$APP_DIR/Tests/CounterAppTests"
cd "$APP_DIR"
git init -q -b main
git config user.email "e2e@bonsai.local"
git config user.name "bonsai-e2e"

cat > Package.swift <<'EOF'
// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "CounterApp",
    targets: [
        .executableTarget(name: "CounterApp"),
        .testTarget(name: "CounterAppTests", dependencies: ["CounterApp"])
    ]
)
EOF

cat > Sources/CounterApp/Counter.swift <<'EOF'
public struct Counter {
    public private(set) var value: Int = 0
    public init() {}
    public mutating func increment() { value += 1 }
}
EOF

cat > Sources/CounterApp/main.swift <<'EOF'
var c = Counter()
c.increment()
print("CounterApp ready: value=\(c.value)")
EOF

cat > Tests/CounterAppTests/CounterTests.swift <<'EOF'
import XCTest
@testable import CounterApp

final class CounterTests: XCTestCase {
    func testIncrement() {
        var c = Counter()
        c.increment()
        XCTAssertEqual(c.value, 1)
    }
}
EOF

echo "API_ENV=staging" > .env
printf ".env\n.build/\n.spm-cache\nDerivedData/\n" > .gitignore

git add Package.swift Sources Tests .gitignore
git commit -q -m "feat: initial CounterApp"

echo ""
echo "=== [1/9] bonsai init + bonsai doctor ==="
bonsai init
test -f .worktreeinclude
grep -q "platform: ios" bonsai.yaml
git add bonsai.yaml .worktreeinclude scripts/
git commit -q -m "chore: add bonsai.yaml, .worktreeinclude, and lifecycle scripts"
bonsai doctor

echo ""
echo "=== [2/9] Worktree #1 via bonsai (feat-decrement) + real swift build/test ==="
bonsai worktree create feat-decrement
WT1="$TMP_DIR/CounterApp-worktrees/feat-decrement"
test -f "$WT1/.env"
test -L "$WT1/.spm-cache"
test -f "$WT1/.bonsai-bootstrapped"

# Make a real Swift code change in Worktree #1 and build + test it
cat > "$WT1/Sources/CounterApp/Counter.swift" <<'EOF'
public struct Counter {
    public private(set) var value: Int = 0
    public init() {}
    public mutating func increment() { value += 1 }
    public mutating func decrement() { value = max(0, value - 1) }
}
EOF
(cd "$WT1" && swift test --disable-sandbox --scratch-path "$WT1/.build" -Xswiftc -module-cache-path -Xswiftc "$TMP_DIR/module-cache")

echo ""
echo "=== [3/9] Worktree #2 simulating Claude Code Desktop (raw git worktree add) ==="
WT2="$TMP_DIR/CounterApp-desktop-wt"
git worktree add -q -b feat-reset "$WT2" main
test -f "$WT2/.env"
test -L "$WT2/.spm-cache"
test -f "$WT2/.bonsai-bootstrapped"
echo "✓ Git post-checkout hook auto-bootstrapped Claude Code Desktop worktree!"
(cd "$WT2" && swift build --disable-sandbox --scratch-path "$WT2/.build" -Xswiftc -module-cache-path -Xswiftc "$TMP_DIR/module-cache")

echo ""
echo "=== [4/9] bonsai worktree list (2 parallel worktrees active) ==="
bonsai worktree list

echo ""
echo "=== [5/9] bonsai sim (auto-read sim.platform + --slim + Android override) ==="
bonsai sim start feat-decrement --device "iPhone 16" --headless --slim --slim-keep photos,icloud --dry-run
bonsai sim slim groups
bonsai sim slim on 11111111-2222-3333-4444-555555555555 --keep photos --dry-run
bonsai sim slim off 11111111-2222-3333-4444-555555555555 --dry-run
bonsai sim start feat-reset --platform android --avd bonsai_base_api35 --headless --memory 2048 --cores 2 --display-size 720x1280 --display-dpi 320 --dry-run
bonsai sim list

echo ""
echo "=== [6/9] bonsai ui (Android XML + iOS JSON unified @e1 refs) ==="
cat > "$TMP_DIR/android.xml" <<'XML'
<?xml version='1.0' encoding='UTF-8' ?>
<hierarchy rotation="0">
  <node class="android.widget.Button" resource-id="com.counter:id/inc_btn" text="+" clickable="true" enabled="true" bounds="[100,500][300,620]" />
</hierarchy>
XML
cat > "$TMP_DIR/ios.json" <<'JSON'
[{"role": "XCUIElementTypeButton", "identifier": "inc_btn", "label": "+", "frame": {"x": 50, "y": 250, "width": 100, "height": 60}}]
JSON
bonsai ui snapshot --target emulator-5554 --from-xml "$TMP_DIR/android.xml" --interactive
bonsai ui tap @e1 --target emulator-5554 --dry-run
IOS_UDID="11111111-2222-3333-4444-555555555555"
bonsai ui snapshot --target "$IOS_UDID" --from-json "$TMP_DIR/ios.json" --interactive
# Default built-in mini XCTest HTTP driver
bonsai ui tap @e1 --target "$IOS_UDID" --dry-run | grep -q "POST http://127.0.0.1:8765/tap"
# Override via --driver flag
bonsai ui tap @e1 --target "$IOS_UDID" --driver /usr/local/bin/custom-axe --dry-run | grep -q "/usr/local/bin/custom-axe tap"
# Override via BONSAI_IOS_UI_DRIVER env var
BONSAI_IOS_UI_DRIVER="/usr/local/bin/custom-axe" bonsai ui tap @e1 --target "$IOS_UDID" --dry-run | grep -q "/usr/local/bin/custom-axe tap"
# Override via bonsai.local.yaml (personal gitignored override)
cat > "$APP_DIR/bonsai.local.yaml" <<'YAML'
ui:
  ios_driver: xctest
  xctest_url: http://127.0.0.1:9999
  bundle_id: com.example.counter
YAML
bonsai ui tap @e1 --target "$IOS_UDID" --dry-run | grep -q "POST http://127.0.0.1:9999/tap"
bonsai ui tap @e1 --target "$IOS_UDID" --dry-run | grep -q "com.example.counter"
rm -f "$APP_DIR/bonsai.local.yaml"
echo "✓ Built-in XCTest default + --driver / env / bonsai.local.yaml overrides verified!"

echo ""
echo "=== [7/9] bonsai cache clone (APFS CoW) + bonsai worktree freeze ==="
test -d "$WT1/.build"
bonsai cache clone "$WT1/.build" "$TMP_DIR/cow-build-copy"
test -d "$TMP_DIR/cow-build-copy"
rm -rf "$TMP_DIR/cow-build-copy"
bonsai worktree freeze feat-decrement
test ! -d "$WT1/.build"
grep -q "decrement" "$WT1/Sources/CounterApp/Counter.swift"
echo "✓ .build removed, source code with uncommitted decrement() preserved!"

echo ""
echo "=== [8/9] Safety guard on dirty archive -> commit -> clean archive ==="
if bonsai worktree archive feat-decrement 2>/dev/null; then
  echo "✗ FAIL: dirty worktree should NOT be archived without --force"
  exit 1
else
  echo "✓ Refused to archive dirty worktree feat-decrement"
fi
git -C "$WT1" add Sources/CounterApp/Counter.swift
git -C "$WT1" commit -q -m "feat: add decrement"
git -C "$APP_DIR" merge -q --no-ff feat-decrement -m "Merge feat-decrement"
bonsai worktree archive feat-decrement --delete-branch
test ! -d "$WT1"

echo ""
echo "=== [9/9] bonsai gc sweeps remaining merged worktree (Claude Code Desktop WT) ==="
bonsai gc --dry-run
bonsai gc
test ! -d "$WT2"

echo ""
echo "=== Final state check ==="
bonsai worktree list
echo ""
echo "✓✓✓ ALL 9 END-TO-END CHECKS PASSED! ✓✓✓"
