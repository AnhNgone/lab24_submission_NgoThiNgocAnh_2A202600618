"""
Secret scanner thay thế git-secrets / TruffleHog cho môi trường chưa cài
được 2 binary đó (Windows, không có Chocolatey).

Dùng làm:
1. Pre-commit hook: scan các file đang staged (`git diff --cached`).
2. Báo cáo độc lập: scan toàn bộ working tree (tương đương `trufflehog git file://.`).

Patterns dựa theo các pattern git-secrets được yêu cầu trong README (Phần 6.1):
- CCCD lộ trong code/config
- password / secret_key hardcode
- AWS access key / secret key
"""
import re
import subprocess
import sys
from pathlib import Path

# Console Windows mặc định dùng codepage (vd cp1252), không in được tiếng Việt
# có dấu -> ép stdout/stderr sang UTF-8 để hook chạy qua git không bị crash.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

EXCLUDED_DIRS = {".git", "venv", "node_modules", "data", "reports", "__pycache__"}

PATTERNS = {
    "VN_CCCD_LEAK": re.compile(r"(?i)(cccd)[:\s]+\d{12}"),
    "HARDCODED_PASSWORD": re.compile(r"(?i)password\s*=\s*[\"'][^\"']+[\"']"),
    "HARDCODED_SECRET_KEY": re.compile(r"(?i)secret_key\s*=\s*[\"'][^\"']+[\"']"),
    "AWS_ACCESS_KEY_ID": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "AWS_SECRET_ACCESS_KEY": re.compile(
        r"(?i)aws_secret(_access)?_key\s*=\s*[\"'][A-Za-z0-9/+=]{40}[\"']"
    ),
}

ALLOWED_EXTENSIONS = {
    ".py", ".csv", ".json", ".yaml", ".yml", ".rego", ".conf", ".md", ".txt", ".env",
}


SUPPRESS_MARKER = "secret-scan: allow"


def scan_text(text: str, source: str) -> list[str]:
    findings = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if SUPPRESS_MARKER in line:
            continue
        for rule_name, pattern in PATTERNS.items():
            if pattern.search(line):
                findings.append(f"{source}:{line_no}: [{rule_name}] {line.strip()[:120]}")
    return findings


def get_staged_files() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        capture_output=True, text=True, check=True,
    )
    return [f for f in result.stdout.splitlines() if f]


def scan_staged() -> list[str]:
    findings = []
    for filepath in get_staged_files():
        path = Path(filepath)
        if path.suffix not in ALLOWED_EXTENSIONS or not path.exists():
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        findings.extend(scan_text(text, filepath))
    return findings


def scan_worktree(root: str = ".") -> list[str]:
    findings = []
    for path in Path(root).rglob("*"):
        if not path.is_file() or path.suffix not in ALLOWED_EXTENSIONS:
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        findings.extend(scan_text(text, str(path)))
    return findings


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "staged"
    findings = scan_staged() if mode == "staged" else scan_worktree()

    if findings:
        print(f"Secret scan ({mode}): phat hien {len(findings)} canh bao:\n")
        for f in findings:
            print(" ", f)
        sys.exit(1)

    print(f"Secret scan ({mode}): khong phat hien secret nao.")
    sys.exit(0)
