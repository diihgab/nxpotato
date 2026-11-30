#!/usr/bin/env python3
"""Lightweight normal-play runner: no benchmark save clone or metric collectors."""
from __future__ import annotations

import argparse
import datetime
import os
import shutil
import signal
import subprocess
from pathlib import Path

from read_env import read

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description='Run an NXNative title through an NXPotato profile')
    ap.add_argument('profile', nargs='?', default='fps-30')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    cfg = read(ROOT / 'config/paths.env')
    profile_path = ROOT / 'profiles' / f'{args.profile}.env'
    if not profile_path.is_file():
        raise SystemExit(f'unknown profile: {args.profile}')
    for key in ('HOST', 'PATCHED_DIR', 'ROMFS', 'ORIGINAL_SAVE', 'BUILD_ROOT'):
        if not Path(cfg[key]).exists():
            raise SystemExit(f'{key} not found: {cfg[key]}')
    env = {key: value for key, value in os.environ.items() if not key.startswith('DM_')}
    env.update(read(ROOT / 'profiles/base.env'))
    if args.profile != 'base':
        env.update(read(profile_path))
    env['DM_ROMFS'] = cfg['ROMFS']
    env['DM_ROOT'] = cfg['BUILD_ROOT']
    baseline_save = ROOT / 'state/test-save-baseline'
    play_save = ROOT / 'state/play-save'
    play_temp = ROOT / 'state/play-temp'
    if not baseline_save.is_dir():
        raise SystemExit(f'normal-play baseline is missing: {baseline_save}')
    env['DM_SAVE'] = str(play_save)
    env['DM_TEMP'] = str(play_temp)
    if args.check:
        print(f'PASS normal-play profile {args.profile}: target FPS {env.get("DM_FPS_TARGET")}')
        print('PASS runtime paths and persistent isolated save source exist')
        print('PASS detailed benchmark instrumentation is disabled; original save will not be written')
        print('CHECK ONLY: dmhost was not started')
        return
    if subprocess.run(['/usr/bin/pgrep', '-x', 'dmhost'], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode == 0:
        raise SystemExit('a dmhost process is already running; refusing a second instance')
    log_dir = ROOT / 'state/logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    if not play_save.exists():
        shutil.copytree(baseline_save, play_save, copy_function=shutil.copy2)
    play_temp.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    log_path = log_dir / f'game-{stamp}-{args.profile}.log'
    print(f'starting normal play: {args.profile}')
    print(f'game log: {log_path}')
    with log_path.open('w') as log:
        child = subprocess.Popen([cfg['HOST'], cfg['PATCHED_DIR']],
                                 cwd=Path(cfg['BUILD_ROOT']) / 'run', env=env,
                                 stdout=log, stderr=subprocess.STDOUT)

        def stop(_signum, _frame):
            if child.poll() is None:
                child.send_signal(signal.SIGTERM)

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        result = child.wait()
    print(f'dmhost exited with status {result}')
    raise SystemExit(result)


if __name__ == '__main__':
    main()
