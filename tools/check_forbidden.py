#!/usr/bin/env python3
"""Fail when publishable files contain common proprietary or secret artifacts."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_SUFFIXES = {'.nsp', '.xci', '.nup', '.nca', '.romfs', '.metallib', '.sav', '.p12', '.mobileprovision'}
FORBIDDEN_NAMES = {'prod.keys', 'title.keys', 'discord.env', 'paths.env'}
CONTENT_PATTERNS = {
    'absolute macOS user path': re.compile(rb'/Users/[A-Za-z0-9._-]+/'),
    'private key': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'GitHub token': re.compile(rb'gh[opsu]_[A-Za-z0-9_]{20,}'),
    'Discord token-like value': re.compile(rb'[A-Za-z0-9_-]{24,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{20,}'),
}


def tracked_files() -> list[Path]:
    result = subprocess.run(['git', 'ls-files'], cwd=ROOT, check=True, capture_output=True, text=True)
    return [ROOT / line for line in result.stdout.splitlines() if line]


def main() -> None:
    problems: list[str] = []
    files = tracked_files()
    for path in files:
        relative = path.relative_to(ROOT)
        if path.suffix.lower() in FORBIDDEN_SUFFIXES or path.name.lower() in FORBIDDEN_NAMES:
            problems.append(f'forbidden filename: {relative}')
            continue
        if path == Path(__file__).resolve():
            continue
        data = path.read_bytes()
        if b'\0' in data[:8192]:
            continue
        for label, pattern in CONTENT_PATTERNS.items():
            if pattern.search(data):
                problems.append(f'{label}: {relative}')
    if problems:
        raise SystemExit('\n'.join(problems))
    print(f'PASS publication safety scan: {len(files)} tracked files')


if __name__ == '__main__':
    main()
