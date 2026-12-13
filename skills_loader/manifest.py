from __future__ import annotations
import os, re
from pathlib import Path

_ID = re.compile(r"^[a-z0-9_]{1,48}$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_PERMS = {"voice", "motion", "audio", "memory", "network"}

def validate_manifest(data: dict, skill_dir: Path) -> dict:
    if not isinstance(data, dict): raise ValueError("manifest must be an object")
    if data.get("schema_version") != 1: raise ValueError("schema_version must equal 1")
    sid = data.get("id")
    if not isinstance(sid, str) or not _ID.fullmatch(sid) or sid.upper() in {"CON","PRN","AUX","NUL"} or sid.upper().startswith(("COM","LPT")) and sid[3:].isdigit():
        raise ValueError("id must be 1-48 lowercase letters, digits, or underscores and not reserved")
    for key in ("name", "description", "author"):
        if not isinstance(data.get(key), str) or not data[key].strip(): raise ValueError(f"{key} must be non-empty")
    if not isinstance(data.get("version"), str) or not _SEMVER.fullmatch(data["version"]): raise ValueError("version must be SemVer")
    perms = data.get("permissions", [])
    if not isinstance(perms, list) or any(not isinstance(p, str) or p not in _PERMS for p in perms): raise ValueError("invalid permissions")
    root = Path(skill_dir).resolve()
    for p in root.rglob("*"):
        if p.is_symlink(): raise ValueError(f"symlink is not allowed: {p}")
    ep = data.get("entrypoints", {})
    if not isinstance(ep, dict): raise ValueError("entrypoints must be an object")
    out_ep = {"prompt":"SKILL.md", "plugin":"plugin.py"}
    out_ep.update(ep)
    for key, value in out_ep.items():
        if not isinstance(value, str): raise ValueError(f"entrypoint {key} must be a path string")
        q = (root / value).resolve()
        if Path(value).is_absolute() or not (q == root or root in q.parents): raise ValueError(f"entrypoint escapes skill directory: {value}")
        if (root / value).is_symlink(): raise ValueError(f"entrypoint is symlink: {value}")
    if "min_openpawpi_version" in data and (not isinstance(data["min_openpawpi_version"], str) or not _SEMVER.fullmatch(data["min_openpawpi_version"])): raise ValueError("min_openpawpi_version must be SemVer")
    if "tags" in data and (not isinstance(data["tags"], list) or any(not isinstance(x, str) for x in data["tags"])): raise ValueError("tags must be a list of strings")
    result = dict(data); result["permissions"] = list(perms); result["entrypoints"] = out_ep
    return result
