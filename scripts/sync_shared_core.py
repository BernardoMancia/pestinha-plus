from __future__ import annotations

import shutil
from pathlib import Path

SHARED_FILES = (
    "pestinha/__init__.py",
    "pestinha/ajustes.py",
    "pestinha/config.py",
    "pestinha/log.py",
    "pestinha/mathutil.py",
    "pestinha/paths.py",
    "pestinha/store.py",
    "pestinha/core/__init__.py",
    "pestinha/core/nervous_system.py",
    "pestinha/core/emotion.py",
    "pestinha/core/homeostasis.py",
    "pestinha/core/motor.py",
    "pestinha/core/conditioning.py",
    "pestinha/core/episodic.py",
    "pestinha/core/protesto.py",
    "pestinha/core/care_state.py",
    "pestinha/core/progression.py",
    "pestinha/core/pet_studio.py",
    "pestinha/core/unified_backup.py",
    "pestinha/core/ai_chat.py",
    "pestinha/core/lan_sync.py",
    "pestinha/core/cognitive_brain.py",
    "pestinha/core/comedy_engine.py",
    "pestinha/core/minigames.py",
)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    pc_root = root / "pc"
    android_root = root / "android"
    for rel in SHARED_FILES:
        src = pc_root / rel
        dst = android_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    print(f"Sincronizados {len(SHARED_FILES)} módulos compartilhados de pc/ -> android/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
