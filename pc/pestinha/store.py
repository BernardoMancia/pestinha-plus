import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

_LOCK_GUARD = threading.Lock()
_PATH_LOCKS: dict[str, threading.RLock] = {}


def _lock_for(path: Path) -> threading.RLock:
    key = str(path.resolve())
    with _LOCK_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _PATH_LOCKS[key] = lock
        return lock


def _fsync_dir(directory: Path):
    if os.name == "nt":
        return
    try:
        fd = os.open(str(directory), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _atomic_write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(4):
            try:
                os.replace(tmp_path, path)
                break
            except PermissionError:
                if attempt >= 3:
                    raise
                time.sleep(0.02 * (attempt + 1))
        _fsync_dir(path.parent)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_json(path, data, indent=None, keep_backup=True):
    path = Path(path)
    texto = json.dumps(data, ensure_ascii=False, indent=indent, allow_nan=False)
    with _lock_for(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        if keep_backup and path.is_file():
            bak = path.with_name(path.name + ".bak")
            fd_b, bak_tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.bak.", suffix=".tmp")
            bak_tmp = Path(bak_tmp_name)
            try:
                os.close(fd_b)
                shutil.copy2(path, bak_tmp)
                os.replace(bak_tmp, bak)
            except OSError:
                try:
                    bak_tmp.unlink(missing_ok=True)
                except OSError:
                    pass
        _atomic_write_text(path, texto)


def _sem_nan(valor):
    raise ValueError(f"constante não permitida no JSON: {valor}")


def _read_bak(path: Path, default):
    bak = path.with_name(path.name + ".bak")
    if bak.is_file():
        try:
            with open(bak, "r", encoding="utf-8") as f:
                return json.loads(f.read(), parse_constant=_sem_nan)
        except (OSError, ValueError):
            pass
    return default


def read_json(path, default=None):
    path = Path(path)
    with _lock_for(path):
        for attempt in range(3):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.loads(f.read(), parse_constant=_sem_nan)
            except FileNotFoundError:
                return _read_bak(path, default)
            except OSError:
                if attempt < 2:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                return _read_bak(path, default)
            except ValueError:
                try:
                    corrupt = path.with_name(f"{path.name}.corrompido")
                    if corrupt.exists():
                        archived = path.with_name(f"{path.name}.corrompido.{time.time_ns()}")
                        os.replace(corrupt, archived)
                    os.replace(path, corrupt)
                except OSError:
                    pass
                return _read_bak(path, default)
        return default


def append_line(path, line):
    path = Path(path)
    with _lock_for(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="") as f:
            f.write(line.rstrip("\n") + "\n")


def read_lines(path):
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return []


def write_lines(path, lines):
    path = Path(path)
    text = "".join(line.rstrip("\n") + "\n" for line in lines)
    with _lock_for(path):
        _atomic_write_text(path, text)
