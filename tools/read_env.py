#!/usr/bin/env python3
import sys
from pathlib import Path


def parse(text: str, source: str = '<memory>') -> dict[str, str]:
    out: dict[str, str] = {}
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            raise SystemExit(f'{source}:{no}: expected KEY=VALUE')
        key, value = line.split('=', 1)
        out[key.strip()] = value
    return out


def read(path: Path) -> dict[str, str]:
    return parse(path.read_text(), str(path))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(f'usage: {sys.argv[0]} ENV_FILE KEY')
    print(read(Path(sys.argv[1]))[sys.argv[2]])

