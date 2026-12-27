import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import uuid


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name("." + uuid.uuid4().hex + ".tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inside(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or Path(name).drive or ".." in Path(name).parts:
        raise ValueError(f"Expected project-relative path: {name!r}")
    p = root / name
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes project: {name}")
    return p


def inventory(directory):
    files = {}
    for p in sorted(directory.rglob("*")):
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError(f"Linked project entries are unsupported: {p}")
        if p.is_file():
            files[p.relative_to(directory).as_posix()] = file_hash(p)
    return files


@contextlib.contextmanager
def locked(project):
    work = inside(project, ".studio")
    work.mkdir(exist_ok=True)
    with inside(project, ".studio/lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0, 2)
            if not lock.tell():
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise ValueError("Another process is operating on this project") from None
        else:
            import fcntl
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("Another process is operating on this project") from None
        yield


def config_for(project):
    cfg = read(inside(project, "project.json"))
    if not isinstance(cfg, dict):
        raise ValueError("project.json must contain an object")
    limits = {"duration": (0.1, 86400), "fps": (1, 120), "quality_threshold": (0, 100),
              "max_revisions": (0, 20), "budget_usd": (0, 1000000)}
    for key, (low, high) in limits.items():
        value = cfg.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high):
            raise ValueError(f"{key} must be between {low} and {high}")
    if cfg.get("mode", "automatic") not in {"automatic","assisted","manual","script-only","edit-only","audio-first","faceless","batch"}:
        raise ValueError("Unknown execution mode")
    if cfg.get("max_revisions", 2) != int(cfg.get("max_revisions", 2)):
        raise ValueError("max_revisions must be an integer")
    if not isinstance(cfg.get("providers",{}),dict) or not isinstance(cfg.get("folders",{}),dict):
        raise ValueError("providers and folders must be objects")
    output = inside(project,cfg.get("output_directory","exports")).resolve()
    protected = ["inputs","raw","references","work",".studio", *cfg.get("folders",{}).values()]
    for entry in protected:
        source = inside(project,entry).resolve()
        if output.is_relative_to(source) or source.is_relative_to(output):
            raise ValueError("output_directory must be separate from inputs and working files")
    for name in [*cfg.get("folders", {}).values(), cfg.get("quality_review", "inputs/quality-review.json")]:
        inside(project, name)
    return cfg
