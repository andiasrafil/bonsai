# Built-in Mini XCTest iOS UI Driver

Zero-dependency, 100% public Apple API (`XCTest` + `Network.framework`, MIT license) driver for `bonsai ui` on iOS Simulators.

## How it works

1. Add `BonsaiUIDriverTests.swift` to a UI Test target in your Xcode project (or dedicated runner `.xcodeproj`).
2. Start the driver on your booted simulator:
   ```bash
   xcodebuild test \
     -project YourRunner.xcodeproj \
     -scheme BonsaiUIDriver \
     -destination "platform=iOS Simulator,id=<UDID>" \
     -only-testing:BonsaiUIDriverTests/testServe
   ```
3. `bonsai ui` automatically talks to `http://127.0.0.1:8765` (override port with `BONSAI_XCTEST_PORT` / `BONSAI_IOS_XCTEST_URL`) and produces the exact same `@e1, @e2...` refs as Android.

## Switching to a Custom iOS Driver (e.g. Custom MIT AXe)

Override at any time via env var or `--driver`:

```bash
# Option 1: Environment variable
export BONSAI_IOS_UI_DRIVER="/path/to/custom-axe"
bonsai ui snapshot --target <UDID>

# Option 2: Per-command flag
bonsai ui snapshot --target <UDID> --driver /path/to/custom-axe
bonsai ui snapshot --target <UDID> --driver xctest
```
