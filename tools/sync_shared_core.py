from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path


def load_manifest(root: Path) -> list[str]:
    manifest = root / "shared-core.txt"
    if not manifest.is_file():
        raise FileNotFoundError(f"Manifesto ausente: {manifest}")
    entries: list[str] = []
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line:
            entries.append(line)
    return entries


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_drift(root: Path, entries: list[str]) -> list[str]:
    pc_root = root / "pc"
    android_root = root / "android"
    drifted: list[str] = []
    for rel in entries:
        src = pc_root / rel
        dst = android_root / rel
        if not src.is_file():
            drifted.append(f"AUSENTE em pc/: {rel}")
        elif not dst.is_file():
            drifted.append(f"AUSENTE em android/: {rel}")
        elif _sha256(src) != _sha256(dst):
            drifted.append(f"DIVERGENTE: {rel}")
    return drifted


def sync_files(root: Path, entries: list[str]) -> int:
    pc_root = root / "pc"
    android_root = root / "android"
    copied = 0
    for rel in entries:
        src = pc_root / rel
        dst = android_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Módulo compartilhado ausente em pc/: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sincroniza e valida o núcleo Python compartilhado entre PC e Android.")
    parser.add_argument("--check", action="store_true", help="Falha com código 1 se houver divergência entre pc/ e android/.")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    entries = load_manifest(root)
    if args.check:
        drifted = check_drift(root, entries)
        if drifted:
            for item in drifted:
                print(f"[DRIFT] {item}", file=sys.stderr)
            print(f"[FAIL] {len(drifted)} módulo(s) divergente(s) de {len(entries)}.", file=sys.stderr)
            return 1
        print(f"[OK] Todos os {len(entries)} módulos compartilhados estão idênticos entre pc/ e android/.")
        return 0
    copied = sync_files(root, entries)
    print(f"Sincronizados {copied} módulos compartilhados de pc/ -> android/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
