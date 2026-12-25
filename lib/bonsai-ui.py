#!/usr/bin/env python3
"""
bonsai-ui — Zero-dependency unified Accessibility UI driver for Android & iOS.

Uses only Python 3 standard library + native SDK CLIs:
- Android: adb (uiautomator dump, input tap/text/swipe, screencap, am start)
- iOS:     xcrun simctl (devices, screenshot, openurl) + pluggable custom iOS
           accessibility driver (e.g. custom MIT AXe) via BONSAI_IOS_UI_DRIVER.

Produces an identical compact @e1, @e2... ref format across both platforms so
QA agents (like Talos) can use one shared prompt & HTML report pipeline.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bonsai_config import load_config

UUID_RE = re.compile(
    r"^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
)
BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def die(msg: str, code: int = 1) -> None:
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(code)


def find_adb() -> Optional[str]:
    found = shutil.which("adb")
    if found:
        return found
    for root in (
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        str(Path.home() / "Library" / "Android" / "sdk"),
    ):
        if not root:
            continue
        candidate = Path(root) / "platform-tools" / "adb"
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def run_cmd(cmd: List[str], check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    if cmd and cmd[0] == "adb":
        resolved = find_adb()
        if resolved:
            cmd = [resolved] + cmd[1:]
    try:
        return subprocess.run(
            cmd,
            check=check,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
            text=True,
        )
    except FileNotFoundError:
        die(f"Required tool not found in PATH: {cmd[0]}")
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or exc.stdout or "").strip()
        die(f"Command failed ({' '.join(cmd)}): {err}")


def detect_platform(target: str, explicit: Optional[str]) -> str:
    if explicit:
        return explicit.lower()
    if target.lower() == "booted" or UUID_RE.match(target):
        return "ios"
    return "android"


def cache_path_for(target: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", target)
    return Path("/tmp") / f"bonsai-ui-{safe}.json"


def save_refs(target: str, platform: str, elements: List[Dict[str, Any]]) -> Path:
    path = cache_path_for(target)
    payload = {
        "target": target,
        "platform": platform,
        "elements": {el["ref"]: el for el in elements},
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_ref(target: str, ref: str) -> Dict[str, Any]:
    path = cache_path_for(target)
    if not path.exists():
        die(f"No snapshot cache for target '{target}'. Run 'bonsai ui snapshot --target {target}' first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    el = data.get("elements", {}).get(ref)
    if not el:
        die(f"Ref '{ref}' not found in latest snapshot for '{target}'. Re-run snapshot.")
    return el


def normalize_android_role(class_name: str, clickable: bool, editable: bool) -> str:
    short = class_name.rsplit(".", 1)[-1].lower()
    if editable or "edittext" in short:
        return "input"
    if "button" in short:
        return "button"
    if "checkbox" in short or "switch" in short or "toggle" in short:
        return "toggle"
    if "textview" in short:
        return "button" if clickable else "text"
    if "imageview" in short:
        return "button" if clickable else "image"
    return "button" if clickable else (short or "view")


def parse_android_xml(xml_text: str, interactive_only: bool = False) -> List[Dict[str, Any]]:
    # uiautomator dump /dev/tty sometimes appends "UI hierchary dumped to: /dev/tty"
    start = xml_text.find("<?xml")
    if start == -1:
        start = xml_text.find("<hierarchy")
    if start == -1:
        die("Could not find XML hierarchy in Android uiautomator output.")
    end = xml_text.rfind("</hierarchy>")
    if end != -1:
        xml_text = xml_text[start : end + len("</hierarchy>")]
    else:
        xml_text = xml_text[start:]

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        die(f"Failed to parse Android uiautomator XML: {exc}")

    elements: List[Dict[str, Any]] = []
    idx = 1

    for node in root.iter("node"):
        res_id = (node.attrib.get("resource-id") or "").strip()
        short_id = res_id.split("/")[-1] if "/" in res_id else res_id
        text = (node.attrib.get("text") or "").strip()
        desc = (node.attrib.get("content-desc") or "").strip()
        cls = (node.attrib.get("class") or "").strip()
        clickable = node.attrib.get("clickable") == "true"
        enabled = node.attrib.get("enabled", "true") == "true"
        focusable = node.attrib.get("focusable") == "true"
        editable = "EditText" in cls or node.attrib.get("password") == "true"
        bounds_str = node.attrib.get("bounds") or ""

        m = BOUNDS_RE.match(bounds_str)
        if not m:
            continue
        x1, y1, x2, y2 = (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
        if x2 <= x1 or y2 <= y1:
            continue

        label = desc or text
        is_interactive = clickable or editable or (focusable and bool(short_id or label))

        if interactive_only and not is_interactive:
            continue
        if not interactive_only and not (is_interactive or short_id or label):
            continue

        role = normalize_android_role(cls, clickable, editable)
        elements.append(
            {
                "ref": f"@e{idx}",
                "role": role,
                "id": short_id,
                "label": label,
                "text": text,
                "bounds": [x1, y1, x2, y2],
                "center": [(x1 + x2) // 2, (y1 + y2) // 2],
                "clickable": clickable,
                "editable": editable,
                "enabled": enabled,
            }
        )
        idx += 1

    return elements


def parse_ios_json(json_text: str, interactive_only: bool = False) -> List[Dict[str, Any]]:
    """
    Normalize a JSON accessibility tree from a custom iOS driver (e.g. AXe / XCTest).
    Accepts either a flat list of nodes or a nested tree with 'children'.
    """
    try:
        raw = json.loads(json_text)
    except json.JSONDecodeError as exc:
        die(f"Failed to parse iOS accessibility JSON: {exc}")

    flat_nodes: List[Dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        flat_nodes.append(node)
        for child in node.get("children") or []:
            walk(child)

    walk(raw)

    elements: List[Dict[str, Any]] = []
    idx = 1

    for node in flat_nodes:
        role_raw = str(node.get("role") or node.get("type") or "view").lower()
        role = role_raw.replace("ax", "").replace("xcuielementtype", "")
        if "textfield" in role or "securetextfield" in role or "searchfield" in role:
            role = "input"
        elif "button" in role:
            role = "button"
        elif "switch" in role or "checkbox" in role:
            role = "toggle"
        elif "statictext" in role:
            role = "text"

        elem_id = str(node.get("id") or node.get("identifier") or node.get("AXUniqueId") or "").strip()
        label = str(node.get("label") or node.get("AXLabel") or node.get("title") or "").strip()
        value = str(node.get("value") or node.get("AXValue") or "").strip()
        enabled = bool(node.get("enabled", True))
        editable = role == "input"
        clickable = bool(node.get("clickable", role in ("button", "toggle", "input", "cell", "link")))

        # Support bounds as [x1,y1,x2,y2] or frame {x,y,width,height}
        bounds: Optional[List[int]] = None
        if isinstance(node.get("bounds"), list) and len(node["bounds"]) == 4:
            bounds = [int(v) for v in node["bounds"]]
        elif isinstance(node.get("frame"), dict):
            fr = node["frame"]
            x = int(fr.get("x", 0))
            y = int(fr.get("y", 0))
            w = int(fr.get("width", 0))
            h = int(fr.get("height", 0))
            if w > 0 and h > 0:
                bounds = [x, y, x + w, y + h]

        if not bounds or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            continue

        if interactive_only and not (clickable or editable):
            continue
        if not interactive_only and not (clickable or editable or elem_id or label):
            continue

        elements.append(
            {
                "ref": f"@e{idx}",
                "role": role,
                "id": elem_id,
                "label": label or value,
                "text": value,
                "bounds": bounds,
                "center": [(bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2],
                "clickable": clickable,
                "editable": editable,
                "enabled": enabled,
            }
        )
        idx += 1

    return elements


def format_elements_compact(elements: List[Dict[str, Any]]) -> str:
    lines: List[str] = []
    for el in elements:
        parts = [f"{el['ref']:<4}", f"[{el['role']}]"]
        if el["id"]:
            parts.append(f'id="{el["id"]}"')
        if el["label"]:
            parts.append(f'label="{el["label"]}"')
        b = el["bounds"]
        parts.append(f"bounds=[{b[0]},{b[1]},{b[2]},{b[3]}]")
        if not el["enabled"]:
            parts.append("(disabled)")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def resolve_coords(target: str, ref_or_coords: str) -> Tuple[int, int]:
    if ref_or_coords.startswith("@"):
        el = load_ref(target, ref_or_coords)
        return int(el["center"][0]), int(el["center"][1])
    if "," in ref_or_coords:
        parts = ref_or_coords.split(",", 1)
        return int(parts[0].strip()), int(parts[1].strip())
    die(f"Expected '@eN' ref or 'x,y' coordinates, got: {ref_or_coords}")
    return (0, 0)


def escape_adb_text(text: str) -> str:
    # adb shell input text expects %s for spaces and shell-safe escaping
    escaped = text.replace("\\", "\\\\").replace(" ", "%s")
    for ch in ('"', "'", "(", ")", "<", ">", "|", ";", "&", "*", "~", "$", "`"):
        escaped = escaped.replace(ch, "\\" + ch)
    return escaped


# ─────────────────────────────────────────────────────────────────────────────
# Commands
# ─────────────────────────────────────────────────────────────────────────────

def cmd_devices(_args: argparse.Namespace) -> None:
    print(f"{'PLATFORM':<10} {'TARGET':<38} {'NAME / STATE'}")
    print("-" * 76)
    found = 0

    if find_adb():
        res = run_cmd(["adb", "devices"], check=False)
        for line in (res.stdout or "").splitlines()[1:]:
            line = line.strip()
            if not line or "\t" not in line:
                continue
            serial, state = line.split("\t", 1)
            print(f"{'android':<10} {serial:<38} {state}")
            found += 1

    if shutil.which("xcrun"):
        res = run_cmd(["xcrun", "simctl", "list", "devices", "booted", "--json"], check=False)
        if res.returncode == 0 and res.stdout:
            try:
                data = json.loads(res.stdout)
                for runtime, devs in data.get("devices", {}).items():
                    rt_short = runtime.rsplit(".", 1)[-1]
                    for d in devs:
                        if d.get("state") == "Booted":
                            print(f"{'ios':<10} {d['udid']:<38} {d['name']} ({rt_short})")
                            found += 1
            except json.JSONDecodeError:
                pass

    if found == 0:
        print("(no booted iOS simulators or connected Android emulators found)")


DEFAULT_XCTEST_URL = "http://127.0.0.1:8765"


def resolve_ios_driver(args: argparse.Namespace) -> Tuple[str, str]:
    """
    Resolve iOS UI driver in priority order:
      1. --driver flag ('xctest' or path to custom CLI like MIT AXe)
      2. BONSAI_IOS_UI_DRIVER env var
      3. bonsai.local.yaml / bonsai.yaml (ui.ios_driver)
      4. Built-in mini XCTest HTTP driver (default)
    Returns: ("xctest", base_url) or ("cli", binary_path)
    """
    cfg = load_config()
    ui_cfg = cfg.get("ui") if isinstance(cfg.get("ui"), dict) else {}

    def xctest_url() -> str:
        raw = (
            getattr(args, "xctest_url", None)
            or os.environ.get("BONSAI_IOS_XCTEST_URL")
            or ui_cfg.get("xctest_url")
            or DEFAULT_XCTEST_URL
        )
        return str(raw).rstrip("/")

    chosen = (
        getattr(args, "driver", None)
        or os.environ.get("BONSAI_IOS_UI_DRIVER", "").strip()
        or str(ui_cfg.get("ios_driver") or "").strip()
        or "xctest"
    )
    if chosen.lower() == "xctest":
        return ("xctest", xctest_url())
    return ("cli", chosen)


def resolve_bundle_id(args: argparse.Namespace) -> Optional[str]:
    if getattr(args, "bundle_id", None):
        return args.bundle_id
    cfg = load_config()
    ui_cfg = cfg.get("ui") if isinstance(cfg.get("ui"), dict) else {}
    val = ui_cfg.get("bundle_id")
    return str(val) if val else None


def xctest_request(base_url: str, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> str:
    url = f"{base_url}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.URLError as exc:
        die(
            f"Built-in XCTest iOS driver unreachable at {url} ({exc.reason}). "
            "Start drivers/ios-xctest/BonsaiUIDriverTests.swift or pass --driver /path/to/custom-axe."
        )
    return ""


def cmd_snapshot(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)

    if args.from_xml:
        xml_text = Path(args.from_xml).read_text(encoding="utf-8")
        elements = parse_android_xml(xml_text, interactive_only=args.interactive)
    elif args.from_json:
        json_text = Path(args.from_json).read_text(encoding="utf-8")
        elements = parse_ios_json(json_text, interactive_only=args.interactive)
    elif platform == "android":
        res = run_cmd(["adb", "-s", args.target, "exec-out", "uiautomator", "dump", "/dev/tty"])
        elements = parse_android_xml(res.stdout, interactive_only=args.interactive)
    else:
        mode, driver = resolve_ios_driver(args)
        if mode == "cli":
            res = run_cmd([driver, "describe-ui", "--udid", args.target, "--json"])
            elements = parse_ios_json(res.stdout, interactive_only=args.interactive)
        else:
            bid = resolve_bundle_id(args)
            query = f"?bundleId={urllib.parse.quote(bid)}" if bid else ""
            raw = xctest_request(driver, "GET", f"/snapshot{query}")
            elements = parse_ios_json(raw, interactive_only=args.interactive)

    save_refs(args.target, platform, elements)

    if args.json:
        print(json.dumps(elements, indent=2))
    else:
        print(format_elements_compact(elements))


def find_yubi() -> Optional[str]:
    p = shutil.which("yubi")
    if p:
        return p
    cand = os.path.expanduser("~/.local/bin/yubi")
    return cand if os.path.isfile(cand) and os.access(cand, os.X_OK) else None


def cmd_tap(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)
    x, y = resolve_coords(args.target, args.ref)

    explicit_driver = getattr(args, "driver", None)
    if explicit_driver == "yubi" or (not explicit_driver and not args.dry_run and find_yubi()):
        yubi_bin = find_yubi() or "yubi"
        cmd = [yubi_bin, "tap", "-t", args.target, "-x", str(x), "-y", str(y)]
        if args.dry_run:
            print("[dry-run]", " ".join(cmd))
            return
        run_cmd(cmd)
        print(f"✓ Tapped {args.ref} at ({x}, {y}) on {args.target} via yubi")
        return

    if platform == "android":
        cmd = ["adb", "-s", args.target, "shell", "input", "tap", str(x), str(y)]
        if args.dry_run:
            print("[dry-run]", " ".join(cmd))
            return
        run_cmd(cmd)
    else:
        mode, driver = resolve_ios_driver(args)
        if mode == "cli":
            cmd = [driver, "tap", "--udid", args.target, "-x", str(x), "-y", str(y)]
            if args.dry_run:
                print("[dry-run]", " ".join(cmd))
                return
            run_cmd(cmd)
        else:
            payload: Dict[str, Any] = {"x": x, "y": y}
            bid = resolve_bundle_id(args)
            if bid:
                payload["bundleId"] = bid
            if args.dry_run:
                print(f"[dry-run] POST {driver}/tap {json.dumps(payload)}")
                return
            xctest_request(driver, "POST", "/tap", payload)

    print(f"✓ Tapped {args.ref} at ({x}, {y}) on {args.target}")


def cmd_type(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)

    if platform == "android":
        cmds: List[List[str]] = []
        if args.ref:
            x, y = resolve_coords(args.target, args.ref)
            cmds.append(["adb", "-s", args.target, "shell", "input", "tap", str(x), str(y)])
        cmds.append(["adb", "-s", args.target, "shell", "input", "text", escape_adb_text(args.text)])
        if args.dry_run:
            for c in cmds:
                print("[dry-run]", " ".join(c))
            return
        for c in cmds:
            run_cmd(c)
    else:
        mode, driver = resolve_ios_driver(args)
        if mode == "cli":
            cmds = []
            if args.ref:
                x, y = resolve_coords(args.target, args.ref)
                cmds.append([driver, "tap", "--udid", args.target, "-x", str(x), "-y", str(y)])
            if os.path.basename(driver) == "yubi":
                cmds.append([driver, "type", "-t", args.target, "--text", args.text])
            else:
                cmds.append([driver, "type", "--udid", args.target, args.text])
            if args.dry_run:
                for c in cmds:
                    print("[dry-run]", " ".join(c))
                return
            for c in cmds:
                run_cmd(c)
        else:
            bid = resolve_bundle_id(args)
            if args.ref:
                x, y = resolve_coords(args.target, args.ref)
                tap_payload: Dict[str, Any] = {"x": x, "y": y}
                if bid:
                    tap_payload["bundleId"] = bid
                if args.dry_run:
                    print(f"[dry-run] POST {driver}/tap {json.dumps(tap_payload)}")
                else:
                    xctest_request(driver, "POST", "/tap", tap_payload)
            type_payload: Dict[str, Any] = {"text": args.text}
            if bid:
                type_payload["bundleId"] = bid
            if args.dry_run:
                print(f"[dry-run] POST {driver}/type {json.dumps(type_payload)}")
                return
            xctest_request(driver, "POST", "/type", type_payload)

    print(f"✓ Typed text into {args.ref or 'focused element'} on {args.target}")


def cmd_swipe(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)
    direction = args.direction.lower()

    # Default logical 1080x1920 fallback for directional swipe
    w, h = 1080, 1920
    if platform == "android" and not args.dry_run and find_adb():
        res = run_cmd(["adb", "-s", args.target, "shell", "wm", "size"], check=False)
        m = re.search(r"(\d+)x(\d+)", res.stdout or "")
        if m:
            w, h = int(m.group(1)), int(m.group(2))

    presets = {
        "up": (w // 2, int(h * 0.75), w // 2, int(h * 0.25)),
        "down": (w // 2, int(h * 0.25), w // 2, int(h * 0.75)),
        "left": (int(w * 0.8), h // 2, int(w * 0.2), h // 2),
        "right": (int(w * 0.2), h // 2, int(w * 0.8), h // 2),
    }

    if direction in presets:
        x1, y1, x2, y2 = presets[direction]
    else:
        parts = direction.split(",")
        if len(parts) != 4:
            die("Swipe expects up|down|left|right or x1,y1,x2,y2")
        x1, y1, x2, y2 = (int(p.strip()) for p in parts)

    if platform == "android":
        cmd = [
            "adb", "-s", args.target, "shell", "input", "swipe",
            str(x1), str(y1), str(x2), str(y2), str(args.ms),
        ]
        if args.dry_run:
            print("[dry-run]", " ".join(cmd))
            return
        run_cmd(cmd)
    else:
        mode, driver = resolve_ios_driver(args)
        if mode == "cli":
            cmd = [
                driver, "swipe", "--udid", args.target,
                "--start-x", str(x1), "--start-y", str(y1),
                "--end-x", str(x2), "--end-y", str(y2),
            ]
            if args.dry_run:
                print("[dry-run]", " ".join(cmd))
                return
            run_cmd(cmd)
        else:
            payload: Dict[str, Any] = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
            bid = resolve_bundle_id(args)
            if bid:
                payload["bundleId"] = bid
            if args.dry_run:
                print(f"[dry-run] POST {driver}/swipe {json.dumps(payload)}")
                return
            xctest_request(driver, "POST", "/swipe", payload)

    print(f"✓ Swiped {args.direction} on {args.target}")


def cmd_screenshot(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    if platform == "android":
        if args.dry_run:
            print(f"[dry-run] adb -s {args.target} exec-out screencap -p > {out}")
            return
        adb_bin = find_adb() or "adb"
        with out.open("wb") as f:
            subprocess.run([adb_bin, "-s", args.target, "exec-out", "screencap", "-p"], check=True, stdout=f)
    else:
        cmd = ["xcrun", "simctl", "io", args.target, "screenshot", str(out)]
        if args.dry_run:
            print("[dry-run]", " ".join(cmd))
            return
        run_cmd(cmd)
    print(f"✓ Saved screenshot -> {out}")


def cmd_open_url(args: argparse.Namespace) -> None:
    platform = detect_platform(args.target, args.platform)
    if platform == "android":
        cmd = ["adb", "-s", args.target, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", args.url]
    else:
        cmd = ["xcrun", "simctl", "openurl", args.target, args.url]

    if args.dry_run:
        print("[dry-run]", " ".join(cmd))
        return
    run_cmd(cmd)
    print(f"✓ Opened URL on {args.target}: {args.url}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bonsai ui", description="Unified zero-dependency mobile UI driver (Android & iOS)")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("devices", help="List booted iOS simulators and Android emulators").set_defaults(func=cmd_devices)

    def add_target_flags(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target", "-t", required=True, help="Device target (e.g. emulator-5554 or iOS Simulator UDID)")
        sp.add_argument("--platform", "-p", choices=["android", "ios"], help="Override platform auto-detection")
        sp.add_argument("--driver", help="iOS UI driver override: 'xctest' (built-in default) or path to custom CLI (e.g. AXe)")
        sp.add_argument("--xctest-url", help="Built-in XCTest HTTP driver URL (default: http://127.0.0.1:8765)")
        sp.add_argument("--bundle-id", help="Optional iOS app bundle identifier for XCTest driver")

    sp_snap = sub.add_parser("snapshot", help="Capture compact @e1 accessibility snapshot")
    add_target_flags(sp_snap)
    sp_snap.add_argument("--interactive", "-i", action="store_true", help="Only include clickable/editable elements")
    sp_snap.add_argument("--json", action="store_true", help="Output normalized JSON")
    sp_snap.add_argument("--from-xml", help="Parse an Android uiautomator XML file (offline/test mode)")
    sp_snap.add_argument("--from-json", help="Parse an iOS accessibility JSON file (offline/test mode)")
    sp_snap.set_defaults(func=cmd_snapshot)

    sp_tap = sub.add_parser("tap", help="Tap an @eN ref or x,y coordinate")
    sp_tap.add_argument("ref", help="Element ref (e.g. @e1) or x,y")
    add_target_flags(sp_tap)
    sp_tap.add_argument("--dry-run", action="store_true")
    sp_tap.set_defaults(func=cmd_tap)

    sp_type = sub.add_parser("type", help="Type text into an @eN ref (optional) or focused input")
    sp_type.add_argument("text", help="Text to input")
    sp_type.add_argument("--ref", help="Optional @eN ref to tap before typing")
    add_target_flags(sp_type)
    sp_type.add_argument("--dry-run", action="store_true")
    sp_type.set_defaults(func=cmd_type)

    sp_swipe = sub.add_parser("swipe", help="Swipe up|down|left|right or x1,y1,x2,y2")
    sp_swipe.add_argument("direction", help="up|down|left|right or x1,y1,x2,y2")
    add_target_flags(sp_swipe)
    sp_swipe.add_argument("--ms", type=int, default=300, help="Swipe duration in ms (Android)")
    sp_swipe.add_argument("--dry-run", action="store_true")
    sp_swipe.set_defaults(func=cmd_swipe)

    sp_shot = sub.add_parser("screenshot", help="Save device screenshot to PNG")
    sp_shot.add_argument("output", help="Output PNG path")
    add_target_flags(sp_shot)
    sp_shot.add_argument("--dry-run", action="store_true")
    sp_shot.set_defaults(func=cmd_screenshot)

    sp_url = sub.add_parser("open-url", help="Open deep link / URL on device")
    sp_url.add_argument("url", help="URL or deep link")
    add_target_flags(sp_url)
    sp_url.add_argument("--dry-run", action="store_true")
    sp_url.set_defaults(func=cmd_open_url)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
