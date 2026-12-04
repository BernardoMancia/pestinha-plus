from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_VALUE_NAME = "PestinhaPlus"


def build_autostart_command(script_path: Path | None = None, direct: bool = True) -> str:
    flag = " --direto" if direct else ""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"{flag}'
    exe = Path(sys.executable).resolve()
    pythonw = exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.is_file() else exe
    main_py = Path(script_path).resolve() if script_path is not None else (Path(__file__).resolve().parents[2] / "main.py")
    return f'"{runner}" "{main_py}"{flag}'


def is_autostart_enabled(registry_mod=None) -> bool:
    if registry_mod is None and sys.platform != "win32":
        return False
    try:
        reg = registry_mod
        if reg is None:
            import winreg as reg
        with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, reg.KEY_READ) as key:
            val, _kind = reg.QueryValueEx(key, APP_VALUE_NAME)
            return bool(str(val or "").strip())
    except OSError:
        return False
    except Exception:
        return False


def set_autostart(enabled: bool, script_path: Path | None = None, registry_mod=None) -> tuple[bool, str]:
    if registry_mod is None and sys.platform != "win32":
        return False, "Inicialização automática disponível nativamente no Windows."
    try:
        reg = registry_mod
        if reg is None:
            import winreg as reg
        with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, reg.KEY_SET_VALUE) as key:
            if enabled:
                cmd = build_autostart_command(script_path=script_path, direct=True)
                reg.SetValueEx(key, APP_VALUE_NAME, 0, reg.REG_SZ, cmd)
                parts = cmd.split('"')
                label = os.path.basename(parts[1]) if len(parts) > 1 else APP_VALUE_NAME
                return True, f"Ativado para iniciar com o Windows ({label})."
            try:
                reg.DeleteValue(key, APP_VALUE_NAME)
            except FileNotFoundError:
                pass
            return True, "Removido da inicialização automática do Windows."
    except Exception as exc:
        return False, f"Não foi possível atualizar inicialização automática: {exc}"
