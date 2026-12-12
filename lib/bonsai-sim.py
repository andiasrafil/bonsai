#!/usr/bin/env python3
"""
bonsai-sim — Zero-dependency unified lightweight Simulator / Emulator manager
for iOS (xcrun simctl + optional SlimSim viewer) and Android (emulator CLI +
read-only snapshots + port isolation + display size/DPI customization).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bonsai_config import load_config

STATE_FILE = Path.home() / ".cache" / "bonsai" / "sims.json"
SLIMSIM_BIN = Path.home() / ".local" / "share" / "bonsai" / "bin" / "slimsim"

# Curated non-essential iOS Simulator background daemons grouped by category (~140+ services).
# Never touches SpringBoard, BackBoard, XCTest, Accessibility, installd, or core networking/security.
SLIM_DAEMON_GROUPS: Dict[str, List[str]] = {
    "siri": [
        "com.apple.assistantd",
        "com.apple.assistant_service",
        "com.apple.assistant_cdmd",
        "com.apple.siriactionsd",
        "com.apple.siriknowledged",
        "com.apple.sirittsd",
        "com.apple.SiriTTSTrainingAgent",
        "com.apple.siriinferenced",
        "com.apple.siri.context.service",
        "com.apple.siri.activation.service",
        "com.apple.voiced",
        "com.apple.TrialArchivingService",
        "com.apple.triald",
        "com.apple.DictationIM",
        "com.apple.speech.speechsynthesisd",
        "com.apple.speech.localspeechrecognition",
    ],
    "intelligence": [
        "com.apple.modelcatalogd",
        "com.apple.generativeexperiencesd",
        "com.apple.intelligenceplatformd",
        "com.apple.intelligencecontextd",
        "com.apple.intelligenceflowd",
        "com.apple.proactived",
        "com.apple.proactiveeventtrackerd",
        "com.apple.chronod",
        "com.apple.biomesyncd",
        "com.apple.BiomeAgent",
        "com.apple.biome.AccessService",
        "com.apple.peopled",
        "com.apple.feedbackd",
        "com.apple.sensorkitd",
        "com.apple.UsageTrackingAgent",
    ],
    "spotlight": [
        "com.apple.corespotlightd",
        "com.apple.corespotlightservice",
        "com.apple.spotlightknowledged",
        "com.apple.spotlightknowledged.updater",
        "com.apple.spotlightknowledged.importer",
        "com.apple.suggestd",
        "com.apple.duetexpertd",
        "com.apple.knowledge-agent",
        "com.apple.ContextStoreAgent",
        "com.apple.searchpartyd",
        "com.apple.parsecd",
        "com.apple.parsec-fbf",
        "com.apple.reversetemplated",
    ],
    "photos": [
        "com.apple.photoanalysisd",
        "com.apple.mediaanalysisd",
        "com.apple.assetsd",
        "com.apple.cloudphotod",
        "com.apple.photolibraryd",
        "com.apple.Photos.Migration",
        "com.apple.photos.ImageConversionService",
        "com.apple.photos.VideoConversionService",
        "com.apple.cameracaptured",
        "com.apple.medialibraryd",
    ],
    "icloud": [
        "com.apple.cloudd",
        "com.apple.cloudpaird",
        "com.apple.bird",
        "com.apple.apsd.sim",
        "com.apple.syncdefaultsd",
        "com.apple.protectedcloudstorage.protectedcloudkeysyncing",
        "com.apple.familycircled",
        "com.apple.findmydeviced",
        "com.apple.fmfd",
        "com.apple.fmd",
        "com.apple.icloud.searchpartyd",
        "com.apple.icloud.findmydeviced",
        "com.apple.SafariCloudHistoryPushAgent",
        "com.apple.SafariBookmarksSyncAgent",
        "com.apple.akd",
        "com.apple.cdp.daemon",
        "com.apple.followupd",
        "com.apple.kvsd",
    ],
    "health": [
        "com.apple.healthd",
        "com.apple.healthappd",
        "com.apple.healthrecordsd",
        "com.apple.fitnesscoachingd",
        "com.apple.activitysharingd",
        "com.apple.nanoregistryd",
        "com.apple.nanoprefsyncd",
        "com.apple.companionappd",
        "com.apple.pairedsyncd",
    ],
    "media": [
        "com.apple.itunescloudd",
        "com.apple.itunesstored",
        "com.apple.appstored",
        "com.apple.storebookkeeperd",
        "com.apple.mediaremoted",
        "com.apple.Music.MPMusicPlayerApplicationControllerInternal",
        "com.apple.newsd",
        "com.apple.bookassetd",
        "com.apple.bookdatastored",
        "com.apple.podcasts.PodcastsAuthKit",
        "com.apple.TVRemoteConnectionService",
        "com.apple.airplayxpchelper",
        "com.apple.avconferenced",
        "com.apple.callservicesd",
    ],
    "comms": [
        "com.apple.imagent",
        "com.apple.imavagent",
        "com.apple.imtransferagent",
        "com.apple.imautomatichistorydeletionagent",
        "com.apple.identityservicesd",
        "com.apple.idsfoundation",
        "com.apple.email.maild",
        "com.apple.dataaccess.dataaccessd",
        "com.apple.calaccessd",
        "com.apple.remindd",
        "com.apple.contactsd",
        "com.apple.AddressBook.ContactsAccountsService",
        "com.apple.sharingd",
        "com.apple.rapportd",
        "com.apple.CommCenter",
        "com.apple.CommCenterMobileHelper",
    ],
    "wallet": [
        "com.apple.passd",
        "com.apple.financed",
        "com.apple.nfcd",
        "com.apple.seserviced",
    ],
    "homekit": [
        "com.apple.homed",
        "com.apple.homeenergyd",
        "com.apple.matterd",
    ],
    "weather": [
        "com.apple.weatherd",
        "com.apple.stocksd",
    ],
    "maps": [
        "com.apple.geod",
        "com.apple.navd",
        "com.apple.routined",
        "com.apple.locationd",
        "com.apple.Maps.mapspushd",
    ],
    "telemetry": [
        "com.apple.analyticsd",
        "com.apple.diagnosticd",
        "com.apple.osanalytics.osanalyticshelper",
        "com.apple.CrashReporterSupportHelper",
        "com.apple.ReportCrash",
        "com.apple.symptomsd",
        "com.apple.logd_helper",
        "com.apple.mobileassetd",
        "com.apple.softwareupdateservicesd",
        "com.apple.otatask",
        "com.apple.adprivacyd",
        "com.apple.ap.adprivacyd",
        "com.apple.promotedcontentd",
    ],
    "extras": [
        "com.apple.tipsd",
        "com.apple.gamed",
        "com.apple.GameController.gamecontrollerd",
        "com.apple.shortcuts.ViewService",
        "com.apple.siri.shortcuts",
        "com.apple.ScreenTimeAgent",
        "com.apple.dmd",
        "com.apple.managedconfiguration.mdmd",
        "com.apple.askpermissiond",
        "com.apple.ClassKit.progressd",
        "com.apple.printd",
        "com.apple.QuickLookThumbnailing",
        "com.apple.translationd",
        "com.apple.textunderstandingd",
        "com.apple.Stickers.UserGenerated",
    ],
}

# Curated non-essential Android Emulator background packages grouped by category (~65+ packages).
# Never touches SystemUI, PackageManager, WebView, or core Android runtime.
ANDROID_SLIM_GROUPS: Dict[str, List[str]] = {
    "assistant": [
        "com.google.android.googlequicksearchbox",
        "com.google.android.as",
        "com.google.android.as.oss",
        "com.google.android.tts",
        "com.google.android.marvin.talkback",
        "com.google.android.projection.gearhead",
    ],
    "photos": [
        "com.google.android.apps.photos",
        "com.android.camera2",
        "com.google.android.GoogleCamera",
        "com.android.gallery3d",
    ],
    "media": [
        "com.google.android.youtube",
        "com.google.android.apps.youtube.music",
        "com.google.android.videos",
        "com.google.android.apps.books",
        "com.google.android.apps.magazines",
        "com.google.android.apps.podcasts",
        "com.android.musicfx",
    ],
    "maps": [
        "com.google.android.apps.maps",
    ],
    "browser": [
        "com.android.chrome",
    ],
    "productivity": [
        "com.google.android.apps.docs",
        "com.google.android.calendar",
        "com.google.android.gm",
        "com.google.android.keep",
        "com.google.android.deskclock",
        "com.google.android.calculator",
        "com.google.android.apps.nbu.files",
        "com.google.android.apps.docs.editors.docs",
    ],
    "comms": [
        "com.google.android.apps.messaging",
        "com.google.android.dialer",
        "com.google.android.contacts",
        "com.google.android.apps.tachyon",
        "com.android.messaging",
        "com.android.dialer",
        "com.android.contacts",
        "com.android.calllogbackup",
        "com.android.cellbroadcastreceiver",
        "com.google.android.cellbroadcastreceiver",
        "com.google.android.ims",
    ],
    "playstore": [
        "com.android.vending",
        "com.google.android.gms.supervision",
        "com.google.android.play.games",
    ],
    "wellbeing": [
        "com.google.android.apps.wellbeing",
        "com.google.android.apps.safetyhub",
        "com.google.android.apps.restore",
        "com.google.android.setupwizard",
    ],
    "ui_extras": [
        "com.android.wallpaper.livepicker",
        "com.android.wallpapercropper",
        "com.android.dreams.basic",
        "com.android.dreams.phototable",
        "com.android.bips",
        "com.android.printspooler",
        "com.android.bookmarkprovider",
        "com.android.egg",
        "com.google.android.apps.wallpaper",
        "com.google.android.apps.pixel.agent",
    ],
    "telemetry": [
        "com.google.android.feedback",
        "com.google.android.partnersetup",
        "com.google.android.onetimeinitializer",
        "com.google.android.configupdater",
        "com.google.mainline.telemetry",
        "com.android.traceur",
        "com.android.hotwordenrollment.okgoogle",
        "com.android.hotwordenrollment.xgoogle",
    ],
}


def resolve_slim_items(platform: str, keep_csv: Optional[str], custom_list_path: Optional[str]) -> List[str]:
    if custom_list_path:
        p = Path(custom_list_path).expanduser()
        if not p.exists():
            die(f"Custom slim list not found: {p}")
        return [
            line.split("#", 1)[0].strip()
            for line in p.read_text(encoding="utf-8").splitlines()
            if line.split("#", 1)[0].strip()
        ]

    groups = SLIM_DAEMON_GROUPS if platform == "ios" else ANDROID_SLIM_GROUPS
    keep = {g.strip().lower() for g in (keep_csv or "").split(",") if g.strip()}
    items: List[str] = []
    for group, services in groups.items():
        if group in keep:
            continue
        items.extend(services)
    return items


def apply_android_slim(target: str, enable: bool, packages: List[str], dry_run: bool) -> None:
    action = "disable-user --user 0" if enable else "enable"
    anim_val = "0" if enable else "1"
    verb = "Slimming" if enable else "Restoring"

    if dry_run:
        info(f"[dry-run] {verb} Android emulator {target}: pm {action} + force-stop on {len(packages)} packages + animations={anim_val}")
        return

    adb_bin = find_android_tool("adb")
    if not adb_bin:
        die("Android 'adb' is required for Android slimming.")

    info(f"{verb} Android emulator {target} ({len(packages)} packages)...")
    pkg_list = " ".join(packages)
    if enable:
        shell_cmd = (
            f"for p in {pkg_list}; do "
            "pm disable-user --user 0 $p >/dev/null 2>&1 || true; "
            "am force-stop $p >/dev/null 2>&1 || true; "
            "done; "
            "settings put global window_animation_scale 0; "
            "settings put global transition_animation_scale 0; "
            "settings put global animator_duration_scale 0; "
            "settings put global background_process_limit 2; "
            "pm trim-caches 256M >/dev/null 2>&1 || true"
        )
    else:
        shell_cmd = (
            f"for p in {pkg_list}; do "
            "pm enable $p >/dev/null 2>&1 || true; "
            "done; "
            "settings put global window_animation_scale 1; "
            "settings put global transition_animation_scale 1; "
            "settings put global animator_duration_scale 1; "
            "settings delete global background_process_limit >/dev/null 2>&1 || true"
        )
    run_cmd([adb_bin, "-s", target, "shell", shell_cmd], check=False)

    ok(f"{'Slimmed' if enable else 'Restored'} Android emulator {target} ({len(packages)} packages, animations={anim_val})")


def apply_slim_to_udid(udid: str, enable: bool, daemons: List[str], reboot: bool, dry_run: bool) -> None:
    action = "disable" if enable else "enable"
    verb = "Slimming" if enable else "Restoring"
    if dry_run:
        info(f"[dry-run] {verb} iOS simulator {udid}: {action} {len(daemons)} non-essential daemons")
        if reboot:
            info(f"[dry-run] xcrun simctl shutdown {udid} && xcrun simctl boot {udid}")
        return

    info(f"{verb} iOS simulator {udid} ({action} {len(daemons)} daemons)...")
    # Simulator must be booted for `simctl spawn ... launchctl`
    run_cmd(["xcrun", "simctl", "boot", udid], check=False)
    # Run all launchctl operations in a single spawn for speed (<1s)
    svc_list = " ".join(daemons)
    shell_cmd = f"for s in {svc_list}; do launchctl {action} system/$s 2>/dev/null || true; done"
    run_cmd(["xcrun", "simctl", "spawn", udid, "/bin/sh", "-c", shell_cmd], check=False)

    if reboot:
        info(f"Rebooting simulator {udid} to apply launchd overrides...")
        run_cmd(["xcrun", "simctl", "shutdown", udid], check=False)
        run_cmd(["xcrun", "simctl", "boot", udid], check=False)
        run_cmd(["xcrun", "simctl", "bootstatus", udid, "-b"])

    ok(f"{'Slimmed' if enable else 'Restored'} iOS simulator {udid} ({len(daemons)} daemons {action}d)")


def die(msg: str, code: int = 1) -> None:
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(code)


def info(msg: str) -> None:
    print(f"▸ {msg}")


def ok(msg: str) -> None:
    print(f"✓ {msg}")


def find_android_tool(name: str) -> Optional[str]:
    found = shutil.which(name)
    if found:
        return found
    sdk_roots = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        str(Path.home() / "Library" / "Android" / "sdk"),
    ]
    sub_dirs = ["platform-tools", "emulator", "cmdline-tools/latest/bin"]
    for root in sdk_roots:
        if not root:
            continue
        for sd in sub_dirs:
            candidate = Path(root) / sd / name
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return None


def run_cmd(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        die(f"Required tool not found: {cmd[0]}")
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or exc.stdout or "").strip()
        die(f"Command failed ({' '.join(cmd)}): {err}")


def load_state() -> Dict[str, Any]:
    if not STATE_FILE.exists():
        return {"instances": {}}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"instances": {}}


def save_state(state: Dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def list_ios_devices() -> List[Dict[str, Any]]:
    res = run_cmd(["xcrun", "simctl", "list", "devices", "available", "--json"], check=False)
    if res.returncode != 0 or not res.stdout:
        return []
    data = json.loads(res.stdout)
    out: List[Dict[str, Any]] = []
    for runtime, devs in data.get("devices", {}).items():
        if "iOS" not in runtime:
            continue
        for d in devs:
            if d.get("isAvailable", True):
                item = dict(d)
                item["runtime"] = runtime
                out.append(item)
    return out


def find_or_create_ios_sim(workspace: str, device_hint: Optional[str]) -> Dict[str, Any]:
    sim_name = f"bonsai-{workspace}"
    devices = list_ios_devices()
    if not devices:
        die("No available iOS simulator runtimes found via 'xcrun simctl list devices available'.")

    # Reuse existing workspace simulator if present
    for d in devices:
        if d["name"] == sim_name:
            return d

    # Find a base iPhone device to clone (much faster than creating from scratch)
    preferred = device_hint or "iPhone"
    base = None
    for d in devices:
        if preferred.lower() in d["name"].lower() and not d["name"].startswith("bonsai-"):
            base = d
            break
    if not base:
        base = devices[0]

    info(f"Cloning iOS simulator '{base['name']}' -> '{sim_name}'...")
    res = run_cmd(["xcrun", "simctl", "clone", base["udid"], sim_name])
    new_udid = res.stdout.strip().splitlines()[-1].strip()
    return {"udid": new_udid, "name": sim_name, "runtime": base["runtime"], "state": "Shutdown"}


def allocate_android_port(state: Dict[str, Any]) -> int:
    used = {
        int(v["port"])
        for v in state.get("instances", {}).values()
        if v.get("platform") == "android" and v.get("port")
    }
    adb = find_android_tool("adb")
    if adb:
        res = run_cmd([adb, "devices"], check=False)
        for line in (res.stdout or "").splitlines():
            if line.startswith("emulator-"):
                try:
                    used.add(int(line.split()[0].split("-")[1]))
                except (IndexError, ValueError):
                    pass
    port = 5554
    while port in used:
        port += 2
    return port


# ─────────────────────────────────────────────────────────────────────────────
# Commands
# ─────────────────────────────────────────────────────────────────────────────

def cmd_start(args: argparse.Namespace) -> None:
    state = load_state()
    cfg = load_config()
    sim_cfg = cfg.get("sim") if isinstance(cfg.get("sim"), dict) else {}

    ws = args.workspace
    platform = args.platform or sim_cfg.get("platform")
    if not platform:
        die("Specify --platform ios|android (or set 'sim.platform' in bonsai.yaml).")
    if platform not in ("ios", "android"):
        die(f"Unsupported sim platform '{platform}'. Use 'ios' or 'android'.")
    state_key = f"{ws}:{platform}"
    device = args.device or sim_cfg.get("device")
    avd = args.avd or sim_cfg.get("avd")
    snapshot = args.snapshot or sim_cfg.get("snapshot")
    headless = True if args.headless else bool(sim_cfg.get("headless", False))
    slim_enabled = True if args.slim else bool(sim_cfg.get("slim", False))
    slim_keep = args.slim_keep or (str(sim_cfg.get("slim_keep")) if sim_cfg.get("slim_keep") else None)
    slim_list = str(sim_cfg.get("slim_list")) if sim_cfg.get("slim_list") else None
    default_mem = 1536 if slim_enabled else 2048
    memory = args.memory if args.memory is not None else int(sim_cfg.get("memory", default_mem))
    cores = args.cores if args.cores is not None else int(sim_cfg.get("cores", 2))
    display_size = args.display_size or sim_cfg.get("display_size")
    display_dpi = args.display_dpi if args.display_dpi is not None else sim_cfg.get("display_dpi")
    window_scale = args.window_scale if args.window_scale is not None else float(sim_cfg.get("window_scale", 0.5))
    viewer_bin = Path(str(sim_cfg.get("viewer_bin", SLIMSIM_BIN))).expanduser()

    if platform == "ios":
        if args.dry_run:
            info(f"[dry-run] Would clone/reuse iOS simulator 'bonsai-{ws}' (device={device or 'iPhone'})")
            info(f"[dry-run] xcrun simctl boot <udid> (headless={headless}, scale={window_scale}, slim={slim_enabled})")
            if slim_enabled:
                daemons = resolve_slim_items("ios", slim_keep, slim_list)
                apply_slim_to_udid("<udid>", True, daemons, reboot=True, dry_run=True)
            return

        sim = find_or_create_ios_sim(ws, device)
        udid = sim["udid"]
        if sim.get("state") != "Booted":
            info(f"Booting iOS simulator {sim['name']} ({udid})...")
            run_cmd(["xcrun", "simctl", "boot", udid], check=False)
            run_cmd(["xcrun", "simctl", "bootstatus", udid, "-b"])

        if slim_enabled and not state.get("instances", {}).get(state_key, {}).get("slimmed"):
            daemons = resolve_slim_items("ios", slim_keep, slim_list)
            apply_slim_to_udid(udid, True, daemons, reboot=True, dry_run=False)

        if not headless:
            if viewer_bin.exists():
                info(f"Launching lightweight viewer ({viewer_bin}, scale={window_scale})...")
                subprocess.Popen([str(viewer_bin), "--udid", udid, "--scale", str(window_scale)])
            else:
                info("Lightweight viewer not installed; running headless (or pass 'open -a Simulator').")

        state["instances"][state_key] = {
            "workspace": ws,
            "platform": "ios",
            "target": udid,
            "name": sim["name"],
            "headless": headless,
            "slimmed": slim_enabled,
            "window_scale": window_scale,
            "worktree_path": os.environ.get("BONSAI_WORKTREE_PATH", ""),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        ok(f"iOS simulator ready: {sim['name']}  target={udid}")
        return

    # Android
    emulator_bin = find_android_tool("emulator")
    adb_bin = find_android_tool("adb")
    if not args.dry_run and (not emulator_bin or not adb_bin):
        die("Android 'emulator' and 'adb' tools are required (check ANDROID_HOME or ~/Library/Android/sdk).")

    # Idempotency: reuse already-running emulator for this workspace
    existing = state.get("instances", {}).get(state_key)
    if existing and existing.get("platform") == "android" and not args.dry_run and adb_bin:
        res = run_cmd([adb_bin, "devices"], check=False)
        if f"{existing['target']}\tdevice" in (res.stdout or ""):
            ok(f"Android emulator already running for '{ws}': {existing['target']}")
            return

    if not avd and not args.dry_run and emulator_bin:
        res = run_cmd([emulator_bin, "-list-avds"], check=False)
        avds = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
        if not avds:
            die("No Android AVDs found. Create one base AVD first (e.g. bonsai_base_api35).")
        avd = avds[0]
    avd = avd or "bonsai_base_api35"

    port = allocate_android_port(state)
    target = f"emulator-{port}"
    cmd = [
        emulator_bin or "emulator",
        "-avd", str(avd),
        "-port", str(port),
        "-read-only",
        "-no-audio",
        "-no-boot-anim",
        "-no-metrics",
        "-camera-back", "none",
        "-camera-front", "none",
        "-memory", str(memory),
        "-cores", str(cores),
    ]
    if headless:
        cmd.append("-no-window")
    if snapshot:
        cmd.extend(["-snapshot", str(snapshot)])

    if args.dry_run:
        print("[dry-run]", " ".join(cmd))
        if display_size:
            print(f"[dry-run] adb -s {target} shell wm size {display_size}")
        if display_dpi:
            print(f"[dry-run] adb -s {target} shell wm density {display_dpi}")
        if slim_enabled:
            pkgs = resolve_slim_items("android", slim_keep, slim_list)
            apply_android_slim(target, True, pkgs, dry_run=True)
        return

    info(f"Starting lightweight Android emulator {target} (avd={avd}, ram={memory}MB, cores={cores})...")
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Wait briefly for adb device registration
    if adb_bin:
        run_cmd([adb_bin, "-s", target, "wait-for-device"], check=False)
        if args.disable_animations:
            for key in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
                run_cmd([adb_bin, "-s", target, "shell", "settings", "put", "global", key, "0"], check=False)
        if display_size:
            run_cmd([adb_bin, "-s", target, "shell", "wm", "size", str(display_size)], check=False)
        if display_dpi:
            run_cmd([adb_bin, "-s", target, "shell", "wm", "density", str(display_dpi)], check=False)
        if slim_enabled:
            pkgs = resolve_slim_items("android", slim_keep, slim_list)
            apply_android_slim(target, True, pkgs, dry_run=False)

    state["instances"][state_key] = {
        "workspace": ws,
        "platform": "android",
        "target": target,
        "port": port,
        "avd": avd,
        "headless": headless,
        "display_size": display_size,
        "display_dpi": display_dpi,
        "worktree_path": os.environ.get("BONSAI_WORKTREE_PATH", ""),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    save_state(state)
    ok(f"Android emulator ready: {target} (avd={avd})")


def find_instance_keys(state: Dict[str, Any], workspace: str, platform: Optional[str]) -> List[str]:
    instances = state.get("instances", {})
    if platform:
        key = f"{workspace}:{platform}"
        return [key] if key in instances else []
    matches = [
        k for k, v in instances.items()
        if k == workspace or v.get("workspace") == workspace or k.startswith(f"{workspace}:")
    ]
    return matches


def cmd_stop(args: argparse.Namespace) -> None:
    state = load_state()
    keys = find_instance_keys(state, args.workspace, args.platform)
    if not keys:
        die(f"No managed simulator/emulator recorded for workspace '{args.workspace}'.")

    for key in keys:
        inst = state["instances"][key]
        if inst["platform"] == "ios":
            run_cmd(["xcrun", "simctl", "shutdown", inst["target"]], check=False)
            ok(f"Stopped iOS simulator {inst['name']} ({inst['target']})")
        else:
            adb = find_android_tool("adb")
            if adb:
                run_cmd([adb, "-s", inst["target"], "emu", "kill"], check=False)
            ok(f"Stopped Android emulator {inst['target']}")


def cmd_delete(args: argparse.Namespace) -> None:
    state = load_state()
    keys = find_instance_keys(state, args.workspace, args.platform)
    if not keys:
        die(f"No managed simulator/emulator recorded for workspace '{args.workspace}'.")

    for key in keys:
        inst = state["instances"].pop(key)
        if inst["platform"] == "ios":
            run_cmd(["xcrun", "simctl", "shutdown", inst["target"]], check=False)
            run_cmd(["xcrun", "simctl", "delete", inst["target"]], check=False)
            ok(f"Deleted iOS simulator {inst['name']} ({inst['target']})")
        else:
            adb = find_android_tool("adb")
            if adb:
                run_cmd([adb, "-s", inst["target"], "emu", "kill"], check=False)
            ok(f"Removed Android emulator entry {inst['target']}")

    save_state(state)


def cmd_list(_args: argparse.Namespace) -> None:
    state = load_state()
    instances = state.get("instances", {})
    print(f"{'WORKSPACE':<20} {'PLATFORM':<9} {'TARGET':<38} {'MODE':<10} {'STATUS'}")
    print("-" * 92)
    if not instances:
        print("(no bonsai-managed simulators/emulators)")
        return

    ios_states = {d["udid"]: d.get("state", "Unknown") for d in list_ios_devices()}
    adb_running = set()
    adb = find_android_tool("adb")
    if adb:
        res = run_cmd([adb, "devices"], check=False)
        for line in (res.stdout or "").splitlines()[1:]:
            if "\tdevice" in line:
                adb_running.add(line.split("\t")[0])

    for ws, inst in instances.items():
        mode = "headless" if inst.get("headless") else "viewer"
        if inst["platform"] == "ios":
            st = ios_states.get(inst["target"], "Missing")
        else:
            st = "Booted" if inst["target"] in adb_running else "Stopped"
        wt = inst.get("worktree_path")
        if wt and not Path(wt).exists():
            st = f"{st} (stale)"
        print(f"{ws:<20} {inst['platform']:<9} {inst['target']:<38} {mode:<10} {st}")


def cmd_clean(args: argparse.Namespace) -> None:
    state = load_state()
    instances = state.get("instances", {})
    to_remove: List[str] = []

    for ws, inst in instances.items():
        wt = inst.get("worktree_path")
        if wt and not Path(wt).exists():
            to_remove.append(ws)

    for ws in to_remove:
        inst = instances[ws]
        if args.dry_run:
            info(f"[dry-run] Would delete stale {inst['platform']} sim for '{ws}' ({inst['target']})")
            continue
        if inst["platform"] == "ios":
            run_cmd(["xcrun", "simctl", "shutdown", inst["target"]], check=False)
            run_cmd(["xcrun", "simctl", "delete", inst["target"]], check=False)
        else:
            adb = find_android_tool("adb")
            if adb:
                run_cmd([adb, "-s", inst["target"], "emu", "kill"], check=False)
        instances.pop(ws, None)
        ok(f"Cleaned stale sim for '{ws}'")

    if not args.dry_run:
        save_state(state)
        if shutil.which("xcrun"):
            run_cmd(["xcrun", "simctl", "delete", "unavailable"], check=False)
        ok(f"Simulator clean complete ({len(to_remove)} stale instance(s) removed).")


def cmd_slim(args: argparse.Namespace) -> None:
    cfg = load_config()
    sim_cfg = cfg.get("sim") if isinstance(cfg.get("sim"), dict) else {}
    keep = args.keep or (str(sim_cfg.get("slim_keep")) if sim_cfg.get("slim_keep") else None)
    custom_list = args.list_file or (str(sim_cfg.get("slim_list")) if sim_cfg.get("slim_list") else None)

    if args.action == "groups":
        print("iOS daemon groups (launchctl):")
        for grp, svcs in SLIM_DAEMON_GROUPS.items():
            print(f"  {grp:<14} {len(svcs)} services")
        print("\nAndroid package groups (adb pm disable-user):")
        for grp, pkgs in ANDROID_SLIM_GROUPS.items():
            print(f"  {grp:<14} {len(pkgs)} packages")
        return

    if not args.target:
        die("Missing target workspace, iOS UDID, or Android serial. Usage: bonsai sim slim on|off <target>")

    state = load_state()
    target = args.target
    platform = args.platform
    state_key = None

    if not platform:
        if target.startswith("emulator-"):
            platform = "android"
        else:
            keys = find_instance_keys(state, target, None)
            if keys:
                state_key = keys[0]
                platform = state["instances"][state_key]["platform"]
                target = state["instances"][state_key]["target"]
            else:
                platform = sim_cfg.get("platform") or "ios"
    else:
        keys = find_instance_keys(state, target, platform)
        if keys:
            state_key = keys[0]
            target = state["instances"][state_key]["target"]

    items = resolve_slim_items(platform, keep, custom_list)
    enable_slim = args.action == "on"

    if platform == "ios":
        apply_slim_to_udid(target, enable_slim, items, reboot=not args.no_reboot, dry_run=args.dry_run)
    else:
        apply_android_slim(target, enable_slim, items, dry_run=args.dry_run)

    if state_key and not args.dry_run:
        state["instances"][state_key]["slimmed"] = enable_slim
        save_state(state)


def cmd_install_viewer(args: argparse.Namespace) -> None:
    src = Path(args.source).resolve()
    if not (src / "Package.swift").exists():
        die(f"No Package.swift found at {src}. Point --source to your Swift SlimSim directory.")
    info(f"Building lightweight iOS viewer locally from {src}...")
    run_cmd(["swift", "build", "-c", "release", "--package-path", str(src)])
    bin_dir = src / ".build" / "release"
    candidates = [p for p in bin_dir.iterdir() if p.is_file() and os.access(p, os.X_OK) and not p.name.endswith(".dSYM")]
    if not candidates:
        die(f"No executable binary found in {bin_dir}")
    SLIMSIM_BIN.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidates[0], SLIMSIM_BIN)
    ok(f"Installed local viewer -> {SLIMSIM_BIN}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bonsai sim", description="Unified lightweight Simulator/Emulator manager (iOS & Android)")
    sub = p.add_subparsers(dest="command", required=True)

    sp_start = sub.add_parser("start", help="Start/boot a lightweight simulator or emulator for a workspace")
    sp_start.add_argument("workspace", help="Workspace / worktree name")
    sp_start.add_argument("--platform", "-p", choices=["ios", "android"], default=None,
                          help="Override platform (default: auto-read from bonsai.yaml)")
    sp_start.add_argument("--device", help="iOS base device name hint (e.g. 'iPhone 16')")
    sp_start.add_argument("--avd", help="Android base AVD name")
    sp_start.add_argument("--snapshot", help="Android snapshot name for fast read-only boot")
    sp_start.add_argument("--headless", action="store_true", help="Run headless (ideal for Talos QA)")
    sp_start.add_argument("--memory", type=int, default=None, help="Android RAM limit in MB (default: 2048 or sim.memory)")
    sp_start.add_argument("--cores", type=int, default=None, help="Android CPU cores (default: 2 or sim.cores)")
    sp_start.add_argument("--display-size", help="Android display resolution override (e.g. 720x1280)")
    sp_start.add_argument("--display-dpi", type=int, default=None, help="Android display DPI override (e.g. 320)")
    sp_start.add_argument("--window-scale", type=float, default=None, help="iOS viewer window scale (default: 0.5 or sim.window_scale)")
    sp_start.add_argument("--slim", action="store_true", help="Disable non-essential iOS daemons (simslim-style) to cut RAM ~4GB -> ~1GB")
    sp_start.add_argument("--slim-keep", help="Comma-separated daemon groups to keep enabled (e.g. photos,icloud)")
    sp_start.add_argument("--disable-animations", action="store_true", default=True)
    sp_start.add_argument("--dry-run", action="store_true")
    sp_start.set_defaults(func=cmd_start)

    sp_stop = sub.add_parser("stop", help="Stop simulator/emulator for a workspace")
    sp_stop.add_argument("workspace")
    sp_stop.add_argument("--platform", "-p", choices=["ios", "android"], default=None)
    sp_stop.set_defaults(func=cmd_stop)

    sp_del = sub.add_parser("delete", help="Stop and delete simulator/emulator for a workspace")
    sp_del.add_argument("workspace")
    sp_del.add_argument("--platform", "-p", choices=["ios", "android"], default=None)
    sp_del.set_defaults(func=cmd_delete)

    sub.add_parser("list", help="List managed simulators/emulators").set_defaults(func=cmd_list)

    sp_clean = sub.add_parser("clean", help="Clean up stale simulators/emulators")
    sp_clean.add_argument("--dry-run", "-n", action="store_true")
    sp_clean.set_defaults(func=cmd_clean)

    sp_slim = sub.add_parser("slim", help="Slim down an iOS simulator or Android emulator (on|off|groups)")
    sp_slim.add_argument("action", choices=["on", "off", "groups"], help="'on' to slim, 'off' to restore, 'groups' to list categories")
    sp_slim.add_argument("target", nargs="?", help="Workspace name, iOS Simulator UDID, or Android serial (e.g. emulator-5554)")
    sp_slim.add_argument("--platform", "-p", choices=["ios", "android"], default=None, help="Override platform auto-detection")
    sp_slim.add_argument("--keep", help="Comma-separated groups to keep enabled (e.g. photos,maps)")
    sp_slim.add_argument("--list-file", help="Path to custom newline-separated daemon/package list")
    sp_slim.add_argument("--no-reboot", action="store_true", help="Skip automatic iOS simulator reboot")
    sp_slim.add_argument("--dry-run", "-n", action="store_true")
    sp_slim.set_defaults(func=cmd_slim)

    sp_inst = sub.add_parser("install-viewer", help="Build SlimSim viewer locally from Swift source (zero Gatekeeper)")
    sp_inst.add_argument("--source", required=True, help="Path to local Swift package directory")
    sp_inst.set_defaults(func=cmd_install_viewer)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
