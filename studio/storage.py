import contextlib
import json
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


def inside(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or Path(name).drive or ".." in Path(name).parts:
        raise ValueError(f"Expected project-relative path: {name!r}")
    p = root / name
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes project: {name}")
    return p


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
