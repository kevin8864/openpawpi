"""Generate nanobot configuration and load PawPi persona files."""
import argparse
import json
from pathlib import Path

def _openpawpi_root(project_root):
    path = Path(project_root).resolve()
    return path if (path / "workspace").exists() or path.name == "OpenPawPi" else path / "Projects" / "OpenPawPi"

def generate_nanobot_config(project_root, gemini_model="gemini-2.5-flash", ollama_model="qwen3.5:2b", backend="auto"):
    root = _openpawpi_root(project_root)
    return {"providers": {"gemini": {"model": gemini_model, "api_key_env": "GEMINI_API_KEY", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"}, "ollama": {"model": ollama_model, "url": "http://localhost:11434", "fallback": True}}, "backend": backend, "workspace": str(root / "workspace"), "mcp_servers": {"openpawpi-ros2-mcp": {"command": "python3", "args": ["-m", "mcp_server", "--backend", backend], "cwd": str(root)}}}

def load_persona(workspace):
    path = Path(workspace)
    names = ["IDENTITY.md", "SOUL.md", "USER.md", "AGENTS.md", "skills/puppypi/SKILL.md"]
    parts = [(path / name).read_text(encoding="utf-8") for name in names if (path / name).exists()]
    skills_dir = path / "skills"
    if skills_dir.is_dir():
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            if skill_md.parent.name != "puppypi":
                parts.append(skill_md.read_text(encoding="utf-8"))
    return "\n\n".join(parts)

def main():
    parser = argparse.ArgumentParser(description="Generate nanobot config")
    parser.add_argument("project_root"); parser.add_argument("-o", "--output", default="nanobot.json")
    parser.add_argument("--backend", choices=["mock", "ros2", "auto"], default="auto")
    args = parser.parse_args(); Path(args.output).write_text(json.dumps(generate_nanobot_config(args.project_root, backend=args.backend), ensure_ascii=False, indent=2), encoding="utf-8")
if __name__ == "__main__": main()
