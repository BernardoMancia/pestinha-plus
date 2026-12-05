import json
import os
import shutil
from pathlib import Path


def write_json(path, data, indent=None, keep_backup=False):
    path = Path(path)
    texto = json.dumps(data, ensure_ascii=False, indent=indent, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    if keep_backup and path.is_file():
        bak = path.with_name(path.name + ".bak")
        bak_tmp = path.with_name(path.name + ".bak.tmp")
        try:
            shutil.copy2(path, bak_tmp)
            os.replace(bak_tmp, bak)
        except OSError:
            pass
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, path)


def _sem_nan(valor):
    raise ValueError(f"constante não permitida no JSON: {valor}")


def read_json(path, default=None):
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.loads(f.read(), parse_constant=_sem_nan)
    except OSError:
        bak = path.with_name(path.name + ".bak")
        if bak.is_file():
            try:
                with open(bak, "r", encoding="utf-8") as f:
                    return json.loads(f.read(), parse_constant=_sem_nan)
            except (OSError, ValueError):
                pass
        return default
    except ValueError:
        try:
            os.replace(path, path.with_name(path.name + ".corrompido"))
        except OSError:
            pass
        bak = path.with_name(path.name + ".bak")
        if bak.is_file():
            try:
                with open(bak, "r", encoding="utf-8") as f:
                    return json.loads(f.read(), parse_constant=_sem_nan)
            except (OSError, ValueError):
                pass
        return default


def append_line(path, line):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(line.rstrip("\n") + "\n")


def read_lines(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return []


def write_lines(path, lines):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line.rstrip("\n") + "\n")
    os.replace(tmp, path)
