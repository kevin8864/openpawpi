#!/usr/bin/env python3
"""Backup and migrate OpenPawPi persistent memory and verified skills."""
from __future__ import annotations
import argparse
import logging
import os
import shutil
import subprocess
import tarfile
from datetime import datetime
from pathlib import Path

LOG = logging.getLogger(__name__)

def snapshot(root: Path, keep: int = 10) -> Path:
    output = root / "data" / "backups"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"openpawpi-{datetime.now():%Y%m%d-%H%M%S-%f}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for path in (root / "workspace", root / "data" / "memory.db"):
            if path.exists():
                tar.add(path, arcname=path.relative_to(root))
    for old in sorted(output.glob("openpawpi-*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)[keep:]:
        old.unlink()
    return archive

def restore(root: Path, archive: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        root_resolved = root.resolve()
        for member in tar.getmembers():
            target = (root / member.name).resolve()
            if target != root_resolved and root_resolved not in target.parents:
                raise ValueError("unsafe archive path")
            if member.issym() or member.islnk():
                raise ValueError("links are not allowed in archives")
        try:
            tar.extractall(root, filter="data")
        except TypeError:
            tar.extractall(root)

def remote_value(remote: str | None) -> str | None:
    return remote or os.getenv("OPENPAWPI_SYNC_REMOTE")

def git_remote_value(remote: str | None) -> str | None:
    return remote or os.getenv("OPENPAWPI_GIT_REMOTE")

def git_sync(root: Path, remote: str | None, pushing: bool, git_dir: Path | None = None) -> bool:
    remote = git_remote_value(remote)
    directory = git_dir or root / "workspace"
    if not remote:
        return False
    try:
        if not (directory / ".git").exists():
            if pushing:
                subprocess.run(["git", "init", str(directory)], check=True, timeout=20)
            else:
                directory.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["git", "clone", remote, str(directory)], check=True, timeout=30)
        if not pushing:
            subprocess.run(["git", "-C", str(directory), "pull", "--rebase", "--autostash"], check=True, timeout=30)
        else:
            subprocess.run(["git", "-C", str(directory), "add", "-A"], check=True, timeout=20)
            changed = subprocess.run(["git", "-C", str(directory), "diff", "--cached", "--quiet"], timeout=20).returncode != 0
            if changed:
                subprocess.run(["git", "-C", str(directory), "-c", "user.name=OpenPawPi", "-c", "user.email=openpawpi@localhost", "commit", "-m", "sync memory"], check=True, timeout=20)
            subprocess.run(["git", "-C", str(directory), "remote", "get-url", "origin"], check=False, stdout=subprocess.DEVNULL)
            if not subprocess.run(["git", "-C", str(directory), "remote"], capture_output=True, text=True).stdout.strip():
                subprocess.run(["git", "-C", str(directory), "remote", "add", "origin", remote], check=True, timeout=20)
            subprocess.run(["git", "-C", str(directory), "push", "-u", "origin", "HEAD"], check=True, timeout=30)
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        LOG.warning("git sync unavailable: %s", exc)
        return False

def push(root: Path, remote: str | None, git_remote: str | None = None, git_dir: Path | None = None) -> bool:
    archive = snapshot(root)
    git_sync(root, git_remote, True, git_dir)
    remote = remote_value(remote)
    if not remote:
        LOG.warning("no sync remote configured; local snapshot retained")
        return False
    try:
        local = Path(remote).expanduser() if ":" not in remote else None
        if local is not None:
            local.mkdir(parents=True, exist_ok=True)
            shutil.copy2(archive, local / archive.name)
        else:
            subprocess.run(["rsync", "-az", str(archive), remote.rstrip("/") + "/"], check=True, timeout=30)
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        LOG.warning("remote unavailable; local snapshot retained: %s", exc)
        return False

def pull(root: Path, remote: str | None, git_remote: str | None = None, git_dir: Path | None = None) -> bool:
    git_sync(root, git_remote, False, git_dir)
    backups = root / "data" / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    remote = remote_value(remote)
    if not remote:
        LOG.warning("no sync remote configured; continuing")
        return False
    try:
        local = Path(remote).expanduser() if ":" not in remote else None
        if local is not None:
            candidates = sorted(local.glob("*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not candidates:
                raise FileNotFoundError("no snapshots")
            archive = candidates[0]
        else:
            temp = backups / "_remote_pull"
            temp.mkdir(parents=True, exist_ok=True)
            subprocess.run(["rsync", "-az", "--timeout=20", remote.rstrip("/") + "/", str(temp) + "/"], check=True, timeout=30)
            candidates = sorted(temp.glob("*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not candidates:
                raise FileNotFoundError("no snapshots")
            archive = candidates[0]
        restore(root, archive)
        return True
    except (OSError, subprocess.SubprocessError, tarfile.TarError, ValueError) as exc:
        LOG.warning("remote unavailable; continuing boot: %s", exc)
        return False

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--remote")
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--pull", action="store_true")
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--keep", type=int, default=10)
    parser.add_argument("--git-remote")
    parser.add_argument("--git-dir", type=Path)
    args = parser.parse_args(argv)
    if args.snapshot:
        print(snapshot(args.root, args.keep))
    elif args.push:
        push(args.root, args.remote, args.git_remote, args.git_dir)
    elif args.pull:
        pull(args.root, args.remote, args.git_remote, args.git_dir)
    elif args.restore:
        restore(args.root, args.restore)
    else:
        parser.error("choose an operation")

if __name__ == "__main__":
    main()
