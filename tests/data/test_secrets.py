"""Credential hygiene: no key-like literals, no env reads in the data path.

The scan walks tracked-source-like directories (everything we could commit)
and skips the read-only ``candidates/`` corpus, VCS metadata and generated
``data/`` artefacts.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

TEXT_SUFFIXES = {
    ".py",
    ".pyi",
    ".md",
    ".json",
    ".jsonc",
    ".toml",
    ".yaml",
    ".yml",
    ".sh",
    ".bash",
    ".cfg",
    ".ini",
    ".txt",
}

SKIP_PARTS = {
    ".git",
    "candidates",
    "data",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".codegraph",
}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private-key-block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("telegram-bot-token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    (
        "assigned-credential",
        re.compile(
            r"(?i)\b(?:api[_-]?key|api[_-]?secret|secret[_-]?key|secret|passphrase|"
            r"private[_-]?key|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*"
            r"[\"'][A-Za-z0-9/+=_-]{16,}[\"']"
        ),
    ),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("long-hex-literal", re.compile(r"\b[0-9a-fA-F]{64}\b")),
)

ALLOWLISTED_HEX = {
    # SHA-256 of the empty string / known documentation values would be listed
    # here if they appeared; the scan currently has none.
}


def _iter_source_files() -> list[Path]:
    files: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_PARTS for part in path.relative_to(REPO_ROOT).parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {
            ".gitignore",
            "Makefile",
        }:
            continue
        files.append(path)
    return files


def test_no_key_like_literals_in_repo_sources() -> None:
    findings: list[str] = []
    for path in _iter_source_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for name, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                value = match.group(0)
                if value in ALLOWLISTED_HEX:
                    continue
                line = text[: match.start()].count("\n") + 1
                line_text = text.splitlines()[line - 1].lower()
                if name == "long-hex-literal" and any(
                    marker in line_text
                    for marker in ("sha256", "checksum", "dataset_sha")
                ):
                    continue
                findings.append(f"{path.relative_to(REPO_ROOT)}:{line}: {name}: {value[:24]!r}")
    assert not findings, "potential credential literals found:\n" + "\n".join(findings)


def test_dotenv_is_gitignored() -> None:
    # ``git check-ignore`` tests the pattern even when the file does not exist.
    result = subprocess.run(
        ["git", "check-ignore", "-q", ".env"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, ".env must be ignored by .gitignore"
    for name in (".env.local", ".env.production"):
        result = subprocess.run(
            ["git", "check-ignore", "-q", name],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"{name} must be ignored by .gitignore"


def test_data_package_never_reads_credentials_from_environment() -> None:
    offenders: list[str] = []
    for path in (REPO_ROOT / "src" / "data").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "os.environ" in text or "os.getenv" in text or "dotenv" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, f"data package must not read credentials/env: {offenders}"
