"""Universal Owner RBAC & Pet Identity manager (supports exclusive rename lock & multi-owner permissions)."""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VALID_PERMISSIONS = frozenset({"rename", "edit_personality", "manage_skills", "enroll_family", "manage_owners"})


class OwnerRBAC:
    """Manages pet identity and owner permissions stored in workspace/owners.json."""

    def __init__(self, workspace_dir: Path | str = "workspace"):
        self.workspace_dir = Path(workspace_dir)
        self.owners_path = self.workspace_dir / "owners.json"
        self.identity_path = self.workspace_dir / "IDENTITY.md"
        self._data = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.owners_path.exists():
            return {"schema_version": 1, "pet_name": "PawPi", "owners": {}}
        try:
            data = json.loads(self.owners_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("owners"), dict):
                data.setdefault("schema_version", 1)
                data.setdefault("pet_name", "PawPi")
                return data
        except Exception:
            pass
        return {"schema_version": 1, "pet_name": "PawPi", "owners": {}}

    def reload(self) -> Dict[str, Any]:
        self._data = self._load()
        return self.get_identity()

    def _save(self) -> None:
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(self.workspace_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_name, self.owners_path)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def _find_owner(self, requester: str) -> tuple[str | None, Dict[str, Any] | None]:
        req = (requester or "").strip().lower()
        if not req:
            return None, None
        for name, meta in (self._data.get("owners") or {}).items():
            if name.strip().lower() == req:
                return name, meta if isinstance(meta, dict) else {}
        return None, None

    def owners_with_permission(self, permission: str) -> List[str]:
        out = []
        for name, meta in (self._data.get("owners") or {}).items():
            perms = meta.get("permissions", []) if isinstance(meta, dict) else []
            if permission in perms:
                out.append(name)
        return out

    def get_identity(self) -> Dict[str, Any]:
        owners = self._data.get("owners") or {}
        return {
            "pet_name": self._data.get("pet_name", "PawPi"),
            "renamed_by": self._data.get("renamed_by"),
            "renamed_at": self._data.get("renamed_at"),
            "rename_owners": self.owners_with_permission("rename"),
            "owners": [
                {
                    "name": k,
                    "role": v.get("role", "owner") if isinstance(v, dict) else "owner",
                    "permissions": list(v.get("permissions", [])) if isinstance(v, dict) else [],
                }
                for k, v in owners.items()
            ],
        }

    def check_permission(self, requester: str, permission: str) -> Dict[str, Any]:
        if permission not in VALID_PERMISSIONS:
            return {"allowed": False, "requester": requester, "permission": permission, "reason": f"unknown permission: {permission}"}
        owners = self._data.get("owners") or {}
        if not owners:
            return {"allowed": True, "requester": requester, "permission": permission, "reason": "open mode (no owners configured)"}
        matched_name, meta = self._find_owner(requester)
        if not matched_name or meta is None:
            return {"allowed": False, "requester": requester, "permission": permission, "reason": "requester is not a registered owner"}
        perms = meta.get("permissions", [])
        if permission in perms:
            return {"allowed": True, "requester": matched_name, "role": meta.get("role", "owner"), "permission": permission}
        return {"allowed": False, "requester": matched_name, "role": meta.get("role", "owner"), "permission": permission, "reason": f"{matched_name} does not have '{permission}' permission"}

    def _update_identity_md(self, new_name: str) -> None:
        if not self.identity_path.exists():
            return
        text = self.identity_path.read_text(encoding="utf-8")
        if re.search(r"^\s*-\s*\*\*Name\*\*:", text, re.M):
            updated = re.sub(r"^(\s*-\s*\*\*Name\*\*:\s*).*$", rf"\g<1>{new_name}", text, count=1, flags=re.M)
        else:
            updated = f"- **Name**: {new_name}\n" + text
        fd, tmp_name = tempfile.mkstemp(dir=str(self.workspace_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(updated)
            os.replace(tmp_name, self.identity_path)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def set_name(self, new_name: str, requester: str) -> Dict[str, Any]:
        clean = (new_name or "").strip()
        if not clean or len(clean) > 32 or any(ord(c) < 32 for c in clean):
            return {"ok": False, "error": "new_name must be 1-32 printable characters"}
        check = self.check_permission(requester, "rename")
        if not check["allowed"]:
            allowed_list = ", ".join(self.owners_with_permission("rename")) or "authorized owner"
            return {"ok": False, "error": f"Permission denied: only {allowed_list} can change my name!", "reason": check.get("reason")}
        old_name = self._data.get("pet_name", "PawPi")
        self._data["pet_name"] = clean
        self._data["renamed_by"] = check.get("requester", requester)
        self._data["renamed_at"] = datetime.now(timezone.utc).isoformat()
        self._save()
        self._update_identity_md(clean)
        return {"ok": True, "old_name": old_name, "pet_name": clean, "renamed_by": self._data["renamed_by"]}
