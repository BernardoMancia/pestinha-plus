import datetime
import os
import threading
from pathlib import Path

MAX_BYTES = 1_000_000
_file = None
_LOCK = threading.Lock()


def setup(path):
    global _file
    with _LOCK:
        _file = Path(path)


def desligar_arquivo():
    global _file
    with _LOCK:
        _file = None


def _trim():
    try:
        if _file is not None and _file.exists() and _file.stat().st_size > MAX_BYTES:
            lines = _file.read_text(encoding="utf-8", errors="replace").splitlines()
            _file.write_text("\n".join(lines[len(lines) // 2:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def log(*parts):
    text = " ".join(str(p) for p in parts)
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"))
    with _LOCK:
        if _file is None:
            return
        try:
            _file.parent.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().isoformat(timespec="seconds")
            with open(_file, "a", encoding="utf-8") as f:
                f.write(f"{stamp} {text}{os.linesep}")
            _trim()
        except OSError:
            pass
