from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

MAX_FILE_BYTES = 5 * 1024 * 1024

ALLOWLIST_PATHS = {
    "android/debug-signing.keystore.b64",
}

FORBIDDEN_EXACT_NAMES = {
    ".env",
    "local.properties",
    "custom-meme.png",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
    "service-account.json",
}

FORBIDDEN_EXTENSIONS = {
    ".jks",
    ".keystore",
    ".p12",
    ".pfx",
    ".pem",
    ".key",
    ".secret",
    ".apk",
    ".aab",
    ".exe",
    ".msi",
    ".zip",
    ".7z",
    ".db",
    ".sqlite",
}

FORBIDDEN_DIR_SEGMENTS = {
    "memory",
    ".venv",
    "venv",
    "releases",
    ".gradle",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b")),
    ("Google / Gemini API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b")),
    ("OpenAI / Anthropic Secret Key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9\-_]{24,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Bearer Token Literal", re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]{28,}=*")),
    ("Restricted Admin Hash Subdomain", re.compile(r"\b[a-z0-9]+-[0-9a-f]{12,}\.[a-z0-9.-]+\.[a-z]{2,}\b", re.I)),
    ("SSH / SFTP Credentials URL", re.compile(r"(?:ssh|sftp|postgres|mysql|mongodb|redis)://[^:\s]+:[^@\s]+@", re.I)),
    (
        "Hardcoded Secret Assignment",
        re.compile(
            r"""(?i)\b(?:api[_-]?key|gemini[_-]?key|auth[_-]?token|access[_-]?token|secret[_-]?key|storePassword|keyPassword)\s*[:=]\s*['"](?!android|changeme|placeholder|test|dummy|example|<|\$\{|%)([A-Za-z0-9!@#$%^&*()_+\-=.,:/]{10,})['"]"""
        ),
    ),
]

ALLOWLIST_LINE_SUBSTRINGS = (
    "androiddebugkey",
    "debug-signing.keystore",
    "storePassword 'android'",
    "keyPassword 'android'",
    "AIza[0-9A-Za-z",
    "ghp|gho|ghu",
    "BEGIN [A-Z0-9 ]*PRIVATE KEY",
)


def run_git(*args: str) -> str:
    res = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"git {' '.join(args)} falhou")
    return res.stdout


def staged_files() -> list[str]:
    out = run_git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    return [line.strip() for line in out.splitlines() if line.strip()]


def tracked_files() -> list[str]:
    out = run_git("ls-files")
    return [line.strip() for line in out.splitlines() if line.strip()]


def is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def audit_file(rel_path: str, repo_root: Path) -> list[str]:
    findings: list[str] = []
    norm = rel_path.replace("\\", "/")
    if norm in ALLOWLIST_PATHS or norm == "scripts/audit_git_commit.py":
        return findings

    p = repo_root / rel_path
    parts = [seg.lower() for seg in Path(norm).parts]
    name = parts[-1]
    ext = Path(name).suffix.lower()

    if name in FORBIDDEN_EXACT_NAMES or name.startswith(".env.") and name != ".env.example":
        findings.append(f"[ARQUIVO PROIBIDO] {norm}: nome sensível não permitido no Git")
    if ext in FORBIDDEN_EXTENSIONS:
        findings.append(f"[EXTENSÃO PROIBIDA] {norm}: extensão '{ext}' não deve ser versionada")
    for seg in parts[:-1]:
        if seg in FORBIDDEN_DIR_SEGMENTS:
            findings.append(f"[PASTA PROIBIDA] {norm}: contém diretório restrito '{seg}/'")
            break

    if not p.is_file():
        return findings

    size = p.stat().st_size
    if size > MAX_FILE_BYTES:
        findings.append(f"[ARQUIVO GRANDE] {norm}: {size / (1024 * 1024):.2f} MB (> 5 MB)")

    try:
        raw = p.read_bytes()
    except OSError as exc:
        findings.append(f"[LEITURA] {norm}: erro ao ler ({exc})")
        return findings

    if is_binary(raw):
        return findings

    text = raw.decode("utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        if any(s in line for s in ALLOWLIST_LINE_SUBSTRINGS):
            continue
        for label, rx in SECRET_PATTERNS:
            if rx.search(line):
                findings.append(f"[SEGREDO DETECTADO: {label}] {norm}:{lineno}")
    return findings


def main() -> int:
    repo_root = Path(run_git("rev-parse", "--show-toplevel").strip())
    scan_all = "--all" in sys.argv
    files = tracked_files() if scan_all else staged_files()

    if not files:
        print("[AUDIT-OK] Nenhum arquivo pendente para auditoria.")
        return 0

    all_findings: list[str] = []
    for rel in files:
        all_findings.extend(audit_file(rel, repo_root))

    print(f"[AUDIT] Arquivos analisados: {len(files)} ({'todos rastreados' if scan_all else 'staging'})")
    if all_findings:
        print("\n!!! COMMIT BLOQUEADO — ITENS SENSÍVEIS/PROIBIDOS ENCONTRADOS !!!")
        for item in all_findings:
            print(f"  - {item}")
        print("\nRemova os arquivos/segredos acima do staging antes de commitar.")
        return 1

    print("[AUDIT-OK] Nenhum token, senha, keystore, dado pessoal ou binário proibido detectado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
