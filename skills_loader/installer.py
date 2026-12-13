from __future__ import annotations
import json, shutil, subprocess, tempfile
from pathlib import Path
from .manifest import validate_manifest

class SkillInstaller:
    def __init__(self, workspace_dir="workspace"):
        self.workspace_dir=Path(workspace_dir); self.skills_dir=self.workspace_dir/"skills"; self.skills_dir.mkdir(parents=True, exist_ok=True)
    def validate(self, skill_dir):
        d=Path(skill_dir); f=d/"skill.json"
        if not f.is_file(): raise ValueError("skill.json not found")
        return validate_manifest(json.loads(f.read_text(encoding="utf-8")), d)
    def install(self, source, overwrite=False, ref=None):
        staging_root=self.workspace_dir/".staging"; staging_root.mkdir(parents=True, exist_ok=True); stage=Path(tempfile.mkdtemp(dir=staging_root)); repo=False
        try:
            src=Path(source)
            if src.is_dir(): shutil.copytree(src, stage/"skill", symlinks=True)
            else:
                subprocess.run(["git","clone","--depth","1",source,str(stage/"skill")],check=True,timeout=30,encoding="utf-8",errors="replace",capture_output=True); repo=True
                if ref:
                    subprocess.run(["git", "fetch", "--depth", "1", "origin", ref], cwd=stage/"skill", check=True, timeout=30, encoding="utf-8", errors="replace", capture_output=True)
                    subprocess.run(["git", "checkout", "--detach", ref], cwd=stage/"skill", check=True, timeout=30, encoding="utf-8", errors="replace", capture_output=True)
                    if len(ref) == 40 and all(c in "0123456789abcdefABCDEF" for c in ref):
                        actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=stage/"skill", text=True).strip()
                        if actual.lower() != ref.lower(): raise ValueError("checked out commit does not match requested ref")
            d=stage/"skill"; manifest=self.validate(d); sid=manifest["id"]; dest=self.skills_dir/sid
            if dest.exists() and not overwrite: raise ValueError(f"skill already installed: {sid}")
            meta={"source":str(source)}
            if (d/".git").exists():
                meta["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=d,text=True).strip()
            (d/".install_meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
            backup=None
            if dest.exists(): backup=Path(tempfile.mkdtemp(dir=staging_root))/"old"; dest.rename(backup)
            try: d.rename(dest)
            except Exception:
                if backup and backup.exists(): backup.rename(dest)
                raise
            if backup: shutil.rmtree(backup.parent,ignore_errors=True)
            return manifest
        finally: shutil.rmtree(stage,ignore_errors=True)
    def list_installed(self):
        out=[]
        for d in sorted(self.skills_dir.iterdir() if self.skills_dir.exists() else []):
            if d.is_dir() and (d/"skill.json").is_file():
                try: out.append(self.validate(d))
                except ValueError: pass
        return out
    def remove(self, skill_id):
        if not isinstance(skill_id,str) or not skill_id.isidentifier() or skill_id != skill_id.lower() or Path(skill_id).name != skill_id: raise ValueError("invalid skill id")
        d=self.skills_dir/skill_id
        if not d.is_dir(): raise ValueError("skill not installed")
        shutil.rmtree(d); return {"id":skill_id,"removed":True}
