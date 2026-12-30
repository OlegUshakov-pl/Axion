#!/usr/bin/env python3
"""Bump the version in VERSION.md by 0.01.

Reads the current "Version X.YY" line, increments the hundredths digit by 1
(0.20 -> 0.21), and writes it back. Called by the pre-commit hook.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / 'VERSION.md'


def current_version(text: str) -> float:
    match = re.search(r'(?i)Version\s+(\d+)\.(\d+)', text)
    if not match:
        raise SystemExit(f'Could not parse version from {VERSION_FILE}')
    major, minor = int(match.group(1)), int(match.group(2))
    return major + minor / 100.0


def main() -> None:
    text = VERSION_FILE.read_text(encoding='utf-8')
    version = current_version(text)
    new = round(version + 0.01, 2)
    new_text = re.sub(
        r'(?i)Version\s+\d+\.\d+',
        f'Version {new:.2f}',
        text,
        count=1,
    )
    VERSION_FILE.write_text(new_text, encoding='utf-8')
    print(f'Version {version:.2f} -> {new:.2f}')


if __name__ == '__main__':
    main()
