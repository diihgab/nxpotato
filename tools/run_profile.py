#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from read_env import read

ROOT = Path(__file__).resolve().parent.parent
METRIC_ENV = {**os.environ, 'LC_ALL': 'C', 'LANG': 'C'}


def parse_number(value: str) -> float:
    """Accept C output and old localized decimal commas defensively."""
    return float(value.strip().replace(',', '.'))


def process_running() -> bool:
    return subprocess.run(['/usr/bin/pgrep', '-x', 'dmhost'], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, env=METRIC_ENV).returncode == 0


def disk_free(path: Path) -> int:
    return shutil.disk_usage(path).free


def vm_stat() -> dict[str, int]:
    text = subprocess.run(['/usr/bin/vm_stat'], capture_output=True, text=True,
                          env=METRIC_ENV, timeout=5).stdout
    m = re.search(r'page size of (\d+) bytes', text)
    page = int(m.group(1)) if m else 16384
    values: dict[str, int] = {}
    for line in text.splitlines():
        if ':' not in line:
            continue
        key, raw = line.split(':', 1)
        n = re.sub(r'[^0-9]', '', raw)
        if n:
            values[key.strip()] = int(n) * page // (1024 * 1024)
    return values


def swap_used_mib() -> float | None:
    text = subprocess.run(['/usr/sbin/sysctl', '-n', 'vm.swapusage'], capture_output=True,
                          text=True, env=METRIC_ENV, timeout=5).stdout
    m = re.search(r'used = ([0-9.]+)([MGT])', text)
    if not m:
        return None
    value = parse_number(m.group(1))
    return value * {'M': 1, 'G': 1024, 'T': 1024 * 1024}[m.group(2)]


def sample_system(pid: int, out: Path, stop: threading.Event) -> None:
    with out.open('w') as f:
        f.write('seconds\trss_mib\tvsz_mib\tcpu_percent\tsystem_wired_mib\t'
                'system_compressed_mib\tsystem_free_mib\tswap_used_mib\n')
        start = time.monotonic()
        try:
            while not stop.wait(1):
                ps = subprocess.run(['/bin/ps', '-o', 'rss=,vsz=,%cpu=', '-p', str(pid)],
                                    capture_output=True, text=True, env=METRIC_ENV,
                                    timeout=5).stdout.split()
                if len(ps) < 3:
                    break
                vm = vm_stat()
                wired = vm.get('Pages wired down', 0)
                compressed = vm.get('Pages occupied by compressor', 0)
                free = vm.get('Pages free', 0) + vm.get('Pages speculative', 0)
                swap = swap_used_mib()
                f.write(f'{time.monotonic()-start:.1f}\t{int(ps[0])/1024:.1f}\t'
                        f'{int(ps[1])/1024:.1f}\t{parse_number(ps[2]):.1f}\t{wired}\t'
                        f'{compressed}\t{free}\t{swap if swap is not None else ""}\n')
                f.flush()
        except Exception as exc:
            # Metrics are optional: never propagate a collector failure to the game runner.
            f.write(f'# collector stopped: {type(exc).__name__}: {exc}\n')
            f.flush()


def fnv1a64(data: bytes) -> str:
    value = 0xcbf29ce484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return f'{value:016x}'


def overlay_metadata(env: dict[str, str]) -> dict | None:
    if not env.get('DM_ROMFS_OVERLAY'):
        return None
    overlay = Path(env['DM_ROMFS_OVERLAY'])
    if not overlay.is_dir():
        raise SystemExit(f'DM_ROMFS_OVERLAY is not a directory: {overlay}')
    if (overlay / 'exefs').exists():
        raise SystemExit(f'overlay unexpectedly contains exefs: {overlay / "exefs"}')
    files = sorted(p for p in overlay.rglob('*') if p.is_file())
    return {
        'root': str(overlay),
        'files': [{'path': str(p.relative_to(overlay)), 'size': p.stat().st_size,
                   'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
                   'fnv1a64': fnv1a64(p.read_bytes())}
                  for p in files],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description='Run one isolated NXPotato benchmark profile')
    ap.add_argument('profile', nargs='?', default='fps-30')
    ap.add_argument('--label', help='short route/scene label stored with the run')
    ap.add_argument('--check', action='store_true',
                    help='validate profile, paths and overlay without creating a run or launching dmhost')
    args = ap.parse_args()

    def terminate_requested(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate_requested)

    cfg = read(ROOT / 'config/paths.env')
    profile = ROOT / 'profiles' / f'{args.profile}.env'
    if not profile.is_file():
        choices = ', '.join(sorted(p.stem for p in (ROOT / 'profiles').glob('*.env')))
        raise SystemExit(f'unknown profile {args.profile!r}; choices: {choices}')
    for key in ('HOST', 'PATCHED_DIR', 'ROMFS', 'ORIGINAL_SAVE'):
        if not Path(cfg[key]).exists():
            raise SystemExit(f'{key} not found: {cfg[key]}')
    env = {key: value for key, value in os.environ.items() if not key.startswith('DM_')}
    env.update(read(ROOT / 'profiles/base.env'))
    if args.profile != 'base':
        env.update(read(profile))
    env['DM_ROMFS'] = cfg['ROMFS']
    env['DM_ROOT'] = cfg['BUILD_ROOT']
    overlay_meta = overlay_metadata(env)
    if args.check:
        print(f'PASS profile {args.profile}: target FPS {env.get("DM_FPS_TARGET")}')
        print('PASS host, modules, RomFS and original save paths exist')
        if overlay_meta:
            print(f'PASS overlay {overlay_meta["root"]}: {len(overlay_meta["files"])} files hashed')
        else:
            print('PASS no overlay configured for this profile')
        print('CHECK ONLY: no run directory or save copy created; dmhost was not started')
        return
    if process_running():
        raise SystemExit('a dmhost process is already running; refusing a second instance')
    if disk_free(ROOT) < 2 * 1024**3:
        raise SystemExit('less than 2 GiB free; refusing to create benchmark artifacts')

    state = ROOT / 'state'
    state.mkdir(exist_ok=True)
    lock_path = state / 'benchmark.lock'
    lock = lock_path.open('a+')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(f'another NXPotato benchmark holds {lock_path}')
    lock.seek(0); lock.truncate(); lock.write(str(os.getpid())); lock.flush()

    baseline_save = state / 'test-save-baseline'
    if not baseline_save.is_dir():
        raise SystemExit(f'initialize the test save first: {ROOT / "bin/refresh-test-save"}')
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    suffix = f'-{re.sub(r"[^A-Za-z0-9_.-]+", "_", args.label)}' if args.label else ''
    run = ROOT / 'runs' / f'{stamp}-{args.profile}{suffix}'
    run.mkdir(parents=True)
    save = run / 'save'
    shutil.copytree(baseline_save, save, copy_function=shutil.copy2)
    (run / 'temp').mkdir()
    (run / 'ctl').write_text('')

    env.update({
        'DM_SAVE': str(save),
        'DM_TEMP': str(run / 'temp'),
        'DM_CTL': str(run / 'ctl'),
        'DM_MEMSTAT': str(run / 'memstat.tsv'),
        'DM_MEMSTAT_WALK': '30',
        'DM_NVN_TSV': str(run / 'frames.tsv'),
        'DM_NVN_TSV_CALLS': '0',
        'DM_FSLOG': str(run / 'fs_reads.tsv'),
        'DM_SLOWFRAME': '1',
        'DM_SAVE_SYNC': '0',
    })
    if overlay_meta:
        env['DM_FSLOG_HASH'] = '1'
    recorded = {k: env[k] for k in sorted(env) if k.startswith('DM_')}
    (run / 'environment.json').write_text(json.dumps(recorded, indent=2) + '\n')
    (run / 'metadata.json').write_text(json.dumps({
        'profile': args.profile, 'label': args.label or '', 'started': stamp,
        'host': cfg['HOST'], 'patched': cfg['PATCHED_DIR'],
        'free_gib_at_start': round(disk_free(ROOT) / 1024**3, 2),
        'original_save': cfg['ORIGINAL_SAVE'], 'test_save': str(save),
        'overlay': overlay_meta,
    }, indent=2) + '\n')

    print(f'run directory: {run}')
    print(f'profile: {args.profile}; target FPS: {env.get("DM_FPS_TARGET")}')
    print('play the fixed route now')
    print('press Enter here at the START of the measured route, then Enter again at its END')
    print('closing the game without markers is also valid, but includes startup in the statistics')
    log = (run / 'log.txt').open('w')
    launched = time.monotonic()
    child = subprocess.Popen([cfg['HOST'], cfg['PATCHED_DIR']], cwd=run, env=env,
                             stdout=log, stderr=subprocess.STDOUT)
    (run / 'pid').write_text(f'{child.pid}\n')
    stop = threading.Event()
    sampler = threading.Thread(target=sample_system,
                               args=(child.pid, run / 'system.tsv', stop), daemon=True)
    sampler.start()
    interrupted = False
    measurement_start = measurement_end = None
    try:
        while child.poll() is None:
            ready, _, _ = select.select([sys.stdin], [], [], 0.25) if sys.stdin.isatty() else ([], [], [])
            if not ready:
                continue
            sys.stdin.readline()
            now = time.monotonic() - launched
            if measurement_start is None:
                measurement_start = now
                print(f'measurement started at {now:.1f} s; press Enter when the route ends')
            else:
                measurement_end = now
                print(f'measurement ended at {now:.1f} s; requesting a final residency census')
                with (run / 'ctl').open('a') as ctl:
                    ctl.write('restop\n')
                time.sleep(1)
                child.send_signal(signal.SIGTERM)
                break
        result = child.wait()
    except KeyboardInterrupt:
        interrupted = True
        child.send_signal(signal.SIGTERM)
        try:
            result = child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            print('dmhost did not exit after SIGTERM; leaving it running for manual inspection', file=sys.stderr)
            result = 124
    finally:
        stop.set(); sampler.join(timeout=3); log.close()
        (run / 'exit.json').write_text(json.dumps({
            'returncode': result, 'interrupted_by_launcher': interrupted,
            'measurement_start_s': measurement_start,
            'measurement_end_s': measurement_end,
            'ended': datetime.datetime.now().isoformat(timespec='seconds')
        }, indent=2) + '\n')
    print(f'game ended with status {result}; analyzing {run.name}')
    subprocess.run([sys.executable, str(ROOT / 'tools/analyze_runs.py'), str(run)], check=False)
    raise SystemExit(result)


if __name__ == '__main__':
    main()

