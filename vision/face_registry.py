"""Persistent, dependency-light face enrollment and recognition."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

YUNET_FILE = "face_detection_yunet_2023mar.onnx"
SFACE_FILE = "face_recognition_sface_2021dec.onnx"
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _default_models_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / "models"


def _is_image_bytes(data: bytes) -> bool:
    return data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"BM", b"RIFF"))


class SFaceExtractor:
    """OpenCV YuNet face detection + SFace 128-dim embedding extractor."""

    def __init__(self, models_dir: Path | str | None = None, score_threshold: float = 0.6):
        os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
        import cv2
        import numpy as np
        if hasattr(cv2, "setLogLevel"):
            cv2.setLogLevel(2)  # ERROR only (silences benign OpenCV 5.x DNN target warnings)

        mdir = Path(models_dir) if models_dir else _default_models_dir()
        det_path = mdir / YUNET_FILE
        rec_path = mdir / SFACE_FILE
        if not det_path.is_file() or not rec_path.is_file():
            raise FileNotFoundError(f"YuNet/SFace models missing in {mdir}")
        self._cv2 = cv2
        self._np = np
        self._detector = cv2.FaceDetectorYN.create(str(det_path), "", (320, 320), score_threshold, 0.3, 5000)
        self._recognizer = cv2.FaceRecognizerSF.create(str(rec_path), "")

    def __call__(self, sample: Any) -> list[float]:
        if isinstance(sample, (list, tuple)):
            return [float(x) for x in sample]
        if not isinstance(sample, (bytes, bytearray, memoryview)):
            raise TypeError("sample must be bytes or a sequence of numbers")
        raw = bytes(sample)
        if not _is_image_bytes(raw):
            return _default_extractor(raw)
        arr = self._np.frombuffer(raw, dtype=self._np.uint8)
        img = self._cv2.imdecode(arr, self._cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("unable to decode image bytes")
        h, w = img.shape[:2]
        max_side = max(h, w)
        if max_side > 1280:
            scale = 1280.0 / max_side
            img = self._cv2.resize(img, (int(w * scale), int(h * scale)))
            h, w = img.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(img)
        if faces is None or len(faces) == 0:
            raise ValueError("no face detected in image")
        best_face = max(faces, key=lambda f: float(f[-1]))
        aligned = self._recognizer.alignCrop(img, best_face)
        feat = self._recognizer.feature(aligned)
        return [float(x) for x in feat.flatten().tolist()]


def _auto_extractor(models_dir: Path | str | None = None) -> Callable:
    try:
        return SFaceExtractor(models_dir=models_dir)
    except Exception:
        return _default_extractor


def _default_extractor(sample: Any) -> list[float]:
    """Return a stable embedding without requiring native vision packages."""
    if isinstance(sample, (list, tuple)):
        return [float(x) for x in sample]
    if not isinstance(sample, (bytes, bytearray, memoryview)):
        raise TypeError("sample must be bytes or a sequence of numbers")
    data = bytes(sample)
    # A byte histogram plus cryptographic digest gives useful deterministic
    # separation for mocked/CI samples while remaining entirely stdlib.
    hist = [0.0] * 32
    for b in data:
        hist[b * 32 // 256] += 1.0
    if data:
        hist = [x / len(data) for x in hist]
    digest = hashlib.sha256(data).digest()
    return hist + [b / 255.0 for b in digest]


class FaceRegistry:
    def __init__(self, faces_dir: Path | str = "workspace/faces", threshold: float = 0.363, extractor: Callable | None = None, models_dir: Path | str | None = None):
        self.faces_dir = Path(faces_dir)
        self.faces_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.faces_dir / "registry.json"
        self.threshold = float(threshold)
        self.extractor = extractor or _auto_extractor(models_dir=models_dir)
        self._data = self._load()

    def _load(self) -> dict:
        if not self.registry_path.exists():
            return {"people": {}}
        try:
            value = json.loads(self.registry_path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) and isinstance(value.get("people", {}), dict) else {"people": {}}
        except (OSError, ValueError) as exc:
            corrupt = self.registry_path.with_name(self.registry_path.name + ".corrupt")
            try:
                os.replace(self.registry_path, corrupt)
            except OSError:
                pass
            log.warning("Malformed face registry moved to %s: %s", corrupt, exc)
            return {"people": {}}

    def _persist(self) -> None:
        payload = json.dumps(self._data, ensure_ascii=False, indent=2)
        fd, temp_name = tempfile.mkstemp(prefix=".registry.", suffix=".tmp", dir=self.faces_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.registry_path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    @staticmethod
    def _safe_name(name: str) -> str:
        if not isinstance(name, str) or not name.strip() or name in (".", ".."):
            raise ValueError("name must be non-empty")
        if "/" in name or "\\" in name or ".." in name:
            raise ValueError("name contains path traversal")
        if name.strip().split(".", 1)[0].upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}:
            raise ValueError("name is a reserved device name")
        safe = re.sub(r"[^\w .-]", "_", name.strip(), flags=re.UNICODE).strip(" .")
        if not safe:
            raise ValueError("name must contain a usable character")
        return safe

    @staticmethod
    def _normalize(vector: list[float]) -> list[float]:
        if not vector or any(not math.isfinite(x) for x in vector):
            raise ValueError("embedding cannot be empty")
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:
            raise ValueError("embedding cannot be zero")
        return [x / norm for x in vector]

    def _embedding(self, sample: Any) -> list[float]:
        return self._normalize(list(self.extractor(sample)))

    def enroll(self, name: str, sample: bytes | list[float], role: str = "guest", notes: str = "", save_sample: bool = True) -> dict:
        safe = self._safe_name(name)
        person_dir = self.faces_dir / safe
        person_dir.mkdir(parents=True, exist_ok=True)
        embedding = self._embedding(sample)
        entry = self._data["people"].setdefault(name, {"name": name, "role": role, "notes": notes, "embeddings": [], "samples": []})
        entry["role"] = role
        entry["notes"] = notes
        if save_sample and isinstance(sample, (bytes, bytearray, memoryview)):
            filename = f"sample_{len(entry['embeddings']) + 1}.bin"
            (person_dir / filename).write_bytes(bytes(sample))
            entry["samples"].append(filename)
        entry["embeddings"].append(embedding)
        self._persist()
        return {"name": name, "role": entry["role"], "notes": entry["notes"], "embeddings": len(entry["embeddings"]), "sample": entry["samples"][-1] if entry["samples"] else None}

    def recognize(self, sample: bytes | list[float]) -> dict:
        vector = self._embedding(sample)
        candidates = []
        for name, person in self._data["people"].items():
            scores = []
            for emb in person.get("embeddings", []):
                if len(vector) != len(emb):
                    continue
                scores.append(sum(a * b for a, b in zip(vector, emb)))
            score = max(scores) if scores else 0.0
            candidates.append({"name": name, "role": person.get("role"), "confidence": float(score)})
        candidates.sort(key=lambda x: x["confidence"], reverse=True)
        best = candidates[0] if candidates else None
        matched = bool(best and best["confidence"] >= self.threshold)
        return {"matched": matched, "name": best["name"] if matched else None, "role": best["role"] if matched else None, "confidence": best["confidence"] if best else 0.0, "candidates": candidates}

    def list_people(self) -> list[dict]:
        return [{"name": n, "role": p.get("role", "guest"), "notes": p.get("notes", ""), "embeddings": len(p.get("embeddings", []))} for n, p in self._data["people"].items()]

    def remove_person(self, name: str) -> bool:
        self._safe_name(name)
        if name not in self._data["people"]:
            return False
        del self._data["people"][name]
        person_dir = self.faces_dir / self._safe_name(name)
        if person_dir.exists():
            for child in person_dir.iterdir():
                if child.is_file(): child.unlink()
            person_dir.rmdir()
        self._persist()
        return True

    def enroll_directory(
        self,
        roles: dict[str, str] | None = None,
        skip_keywords: tuple[str, ...] = ("鬼脸", "funny"),
        reset: bool = True,
    ) -> dict[str, Any]:
        """Batch-enroll all image photos inside <faces_dir>/<PersonName>/* without storing raw copies."""
        roles = roles or {}
        if reset:
            self._data = {"people": {}}
        report: dict[str, Any] = {"engine": type(self.extractor).__name__, "enrolled": {}, "skipped": []}
        for person_dir in sorted(self.faces_dir.iterdir()):
            if not person_dir.is_dir() or person_dir.name.startswith("."):
                continue
            name = person_dir.name
            count = 0
            for img_path in sorted(person_dir.iterdir()):
                if not img_path.is_file() or img_path.suffix.lower() not in _IMAGE_EXTS:
                    continue
                if any(k.lower() in img_path.stem.lower() for k in skip_keywords):
                    report["skipped"].append({"person": name, "file": img_path.name, "reason": "skipped keyword"})
                    continue
                try:
                    self.enroll(name, img_path.read_bytes(), role=roles.get(name, "family"), save_sample=False)
                    count += 1
                except Exception as exc:
                    report["skipped"].append({"person": name, "file": img_path.name, "reason": str(exc)})
            if count:
                report["enrolled"][name] = count
        self._persist()
        return report


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenPawPi local face registry CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_ed = sub.add_parser("enroll-dir", help="Batch-enroll photos from workspace/faces/<Name>/")
    p_ed.add_argument("--faces-dir", default="workspace/faces")
    p_ed.add_argument("--models-dir", default=None)
    p_ls = sub.add_parser("list", help="List enrolled people")
    p_ls.add_argument("--faces-dir", default="workspace/faces")
    args = parser.parse_args()

    reg = FaceRegistry(args.faces_dir, models_dir=getattr(args, "models_dir", None))
    if args.cmd == "list":
        print(json.dumps(reg.list_people(), ensure_ascii=False, indent=2))
        return
    print(json.dumps(reg.enroll_directory(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
