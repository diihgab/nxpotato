#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from read_env import read

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ('NXNATIVE_ROOT', 'BUILD_ROOT', 'HOST', 'PATCHED_DIR', 'ROMFS', 'ORIGINAL_SAVE', 'PYTHON')


def main() -> None:
    parser = argparse.ArgumentParser(description='Validate an NXPotato installation without launching a game')
    parser.add_argument('--config', type=Path, default=ROOT / 'config/paths.env')
    args = parser.parse_args()
    if not args.config.is_file():
        raise SystemExit(f'missing {args.config}; copy config/paths.env.example first')
    config = read(args.config)
    missing = [key for key in REQUIRED if not config.get(key)]
    if missing:
        raise SystemExit(f'missing keys: {", ".join(missing)}')
    absent = [f'{key}={config[key]}' for key in REQUIRED if not Path(config[key]).exists()]
    if absent:
        raise SystemExit('paths not found:\n  ' + '\n  '.join(absent))
    profiles = sorted((ROOT / 'profiles').glob('*.env'))
    if not profiles:
        raise SystemExit('no profiles found')
    for profile in profiles:
        read(profile)
    print(f'PASS configuration: {args.config}')
    print(f'PASS paths: {len(REQUIRED)} required entries exist')
    print(f'PASS profiles: {", ".join(path.stem for path in profiles)}')
    print('CHECK ONLY: dmhost was not started')


if __name__ == '__main__':
    main()
