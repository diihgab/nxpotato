#!/usr/bin/env python3
from __future__ import annotations

import datetime
import shutil
from pathlib import Path

from read_env import read

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    cfg = read(ROOT / 'config/paths.env')
    source = Path(cfg['ORIGINAL_SAVE'])
    if not source.is_dir():
        raise SystemExit(f'original save not found: {source}')
    state = ROOT / 'state'
    state.mkdir(exist_ok=True)
    target = state / 'test-save-baseline'
    if target.exists():
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        archived = state / f'test-save-baseline-{stamp}'
        target.rename(archived)
        print(f'kept previous test-save snapshot as {archived}')
    shutil.copytree(source, target, copy_function=shutil.copy2)
    print(f'created test-save snapshot: {target}')
    print(f'original save was read only: {source}')


if __name__ == '__main__':
    main()

