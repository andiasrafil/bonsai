#!/usr/bin/env python3
"""
Tiny zero-dependency config loader for bonsai.yaml + optional bonsai.local.yaml.
Supports top-level keys and 1-level nested sections (scripts:, sim:, ui:).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


def find_main_repo_root() -> Optional[Path]:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        common = Path(res.stdout.strip())
        if not common.is_absolute():
            common = (Path.cwd() / common).resolve()
        return common.parent
    except Exception:
        return None


def parse_simple_yaml(path: Path) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    if not path.exists():
        return data

    current_section: Optional[str] = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue

        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if ":" not in stripped:
            continue

        key, val = stripped.split(":", 1)
        key = key.strip()
        val = val.strip().strip("\"'")

        if indent == 0:
            if val == "":
                current_section = key
                data.setdefault(key, {})
            else:
                current_section = None
                data[key] = _coerce(val)
        elif current_section is not None and isinstance(data.get(current_section), dict):
            data[current_section][key] = _coerce(val)

    return data


def _coerce(val: str) -> Any:
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    return val


def load_config(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    root = repo_root or find_main_repo_root()
    if not root:
        return {}

    merged = parse_simple_yaml(root / "bonsai.yaml")
    local = parse_simple_yaml(root / "bonsai.local.yaml")

    for k, v in local.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v

    return merged
