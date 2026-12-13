"""Load workspace skills and their optional Python tools."""

from __future__ import annotations

import importlib
import importlib.util
import subprocess
import time
from pathlib import Path
from types import ModuleType
from typing import Any
from .manifest import validate_manifest


class SkillPluginManager:
    """Discover, isolate, and hot reload small skill plugins."""

    def __init__(self, workspace_dir: Path | str = "workspace") -> None:
        self.workspace_dir = Path(workspace_dir)
        self.skills: dict[str, str] = {}
        self.errors: dict[str, str] = {}
        self._tools: dict[str, dict[str, Any]] = {}
        self._modules: dict[str, ModuleType] = {}
        self._reload_number = 0
        self.reload()

    def reload(self, pull_git: bool = False) -> dict[str, Any]:
        if pull_git and (self.workspace_dir / ".git").exists():
            try:
                subprocess.run(
                    ["git", "pull", "--rebase", "--autostash"],
                    cwd=self.workspace_dir,
                    timeout=15,
                    check=False,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            except Exception:
                # A network or git failure must never prevent local loading.
                pass
        self.skills.clear()
        self.errors.clear()
        self._tools.clear()
        self._modules.clear()
        self._reload_number += 1
        importlib.invalidate_caches()
        skills_root = self.workspace_dir / "skills" if (self.workspace_dir / "skills").is_dir() else self.workspace_dir
        if skills_root.is_dir():
            skill_dirs = sorted((p for p in skills_root.iterdir() if p.is_dir() and not p.name.startswith(".")), key=lambda p: p.name)
        else:
            skill_dirs = []
        for skill_dir in skill_dirs:
            skill_name = skill_dir.name
            manifest_file = skill_dir / "skill.json"
            if manifest_file.is_file():
                try:
                    validate_manifest(__import__('json').loads(manifest_file.read_text(encoding='utf-8')), skill_dir)
                except Exception as exc:
                    self.errors[skill_name] = str(exc)
                    continue
            skill_file = skill_dir / "SKILL.md"
            plugin_name = "plugin.py"
            if manifest_file.is_file():
                try:
                    manifest = validate_manifest(__import__('json').loads(manifest_file.read_text(encoding='utf-8')), skill_dir)
                    skill_file = skill_dir / manifest["entrypoints"].get("prompt", "SKILL.md")
                    plugin_name = manifest["entrypoints"].get("plugin", "plugin.py")
                except Exception:
                    continue
            if skill_file.is_file():
                try:
                    self.skills[skill_name] = skill_file.read_text(encoding="utf-8")
                except Exception as exc:
                    self.errors[skill_name] = str(exc)
            plugin_file = skill_dir / plugin_name
            if plugin_file.is_file():
                self._load_plugin(skill_name, plugin_file)
        return {
            "success": True,
            "skills": list(self.skills),
            "plugin_tools": list(self._tools),
            "errors": dict(self.errors),
        }

    def _load_plugin(self, skill_name: str, path: Path) -> None:
        module_name = f"_openpawpi_skill_{skill_name}_{self._reload_number}_{time.time_ns()}"
        try:
            # Compile the current bytes directly so rapid edits cannot be
            # hidden by importlib's timestamp based bytecode cache.
            source = path.read_bytes()
            code = compile(source, str(path), "exec")
            module = ModuleType(module_name)
            module.__file__ = str(path)
            exec(code, module.__dict__)
            tools = getattr(module, "TOOLS")
            if not isinstance(tools, list):
                raise TypeError("TOOLS must be a list")
            handle = getattr(module, "handle")
            if not callable(handle):
                raise TypeError("handle must be callable")
            seen: set[str] = set()
            for tool in tools:
                if not isinstance(tool, dict):
                    raise TypeError("each TOOLS entry must be a dict")
                name = tool.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("tool names must be non-empty strings")
                if name.startswith("puppy_"):
                    raise ValueError(f"reserved tool name: {name}")
                if name in seen:
                    raise ValueError(f"duplicate tool name: {name}")
                seen.add(name)
                if name in self._tools:
                    raise ValueError(f"duplicate tool name: {name}")
                if not isinstance(tool.get("description"), str) or not isinstance(tool.get("inputSchema"), dict):
                    raise ValueError(f"invalid metadata for tool: {name}")
            for tool in tools:
                self._tools[tool["name"]] = {"name": tool["name"], "description": tool["description"], "inputSchema": tool["inputSchema"]}
            self._modules[skill_name] = module
        except Exception as exc:
            self.errors[skill_name] = str(exc)

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(tool) for tool in self._tools.values()]

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    def call_tool(self, name: str, arguments: dict) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {"success": False, "error": f"unknown tool: {name}"}
        for module in self._modules.values():
            if any(t.get("name") == name for t in getattr(module, "TOOLS", [])):
                try:
                    result = module.handle(name, arguments)
                    return result
                except Exception as exc:
                    return {"success": False, "error": str(exc)}
        return {"success": False, "error": f"tool unavailable: {name}"}

    def get_skills_prompt(self) -> str:
        return "\n\n".join(self.skills.values())
