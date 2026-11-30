#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def percentile(values: list[float], p: int) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, max(0, math.ceil(len(values) * p / 100) - 1))]


def rows(path: Path) -> list[list[str]]:
    if not path.is_file():
        return []
    return [line.rstrip('\n').split('\t') for line in path.open(errors='replace')
            if line.strip() and not line.startswith('#')]


def number(value: str) -> float:
    return float(value.replace(',', '.'))


def in_window(value: float, window: tuple[float | None, float | None]) -> bool:
    start, end = window
    return (start is None or value >= start) and (end is None or value <= end)


def frame_metrics(path: Path, window: tuple[float | None, float | None]) -> dict[str, float | int | None]:
    by_frame: dict[int, dict[str, float]] = {}
    for row in rows(path):
        if len(row) != 3 or not row[1].startswith('@'):
            continue
        try:
            by_frame.setdefault(int(row[0]), {})[row[1]] = number(row[2])
        except ValueError:
            pass
    selected = [r for r in by_frame.values() if in_window(r.get('@t_s', -1), window)]
    frame = [r['@frame_ms'] for r in selected if r.get('@frame_ms', 0) > 0]
    gpu = [r['@gpu_ms'] for r in selected if r.get('@gpu_ms', -1) >= 0]
    out: dict[str, float | int | None] = {'frames': len(frame)}
    for name, values in [('frame', frame), ('gpu', gpu)]:
        for p in (50, 95, 99):
            v = percentile(values, p)
            out[f'{name}_p{p}_ms'] = round(v, 2) if v is not None else None
        out[f'{name}_max_ms'] = round(max(values), 2) if values else None
    for threshold in (50, 100, 500, 1000):
        out[f'frames_over_{threshold}ms'] = sum(v > threshold for v in frame)
    out['new_pipelines'] = round(sum(r.get('@pso_new', 0) for r in selected))
    out['new_shader_libraries'] = round(sum(r.get('@lib_new', 0) for r in selected))
    return out


def mem_metrics(path: Path, window: tuple[float | None, float | None]) -> dict[str, float | None]:
    data = rows(path)
    if len(data) < 2:
        return {}
    header = data[0]
    numeric = []
    for row in data[1:]:
        if len(row) < len(header):
            continue
        try:
            record = {header[i]: number(row[i]) for i in range(8)}
            if in_window(record['seconds'], window):
                numeric.append(record)
        except ValueError:
            continue
    out: dict[str, float | None] = {}
    for key in ('phys_footprint', 'metal_alloc', 'internal', 'compressed', 'graphics'):
        vals = [r[key] for r in numeric if key in r]
        out[f'{key}_max_mib'] = round(max(vals), 1) if vals else None
        out[f'{key}_p50_mib'] = round(statistics.median(vals), 1) if vals else None
    return out


def system_metrics(path: Path, window: tuple[float | None, float | None]) -> dict[str, float | None]:
    data = rows(path)
    if len(data) < 2:
        return {}
    header = data[0]
    records = []
    for row in data[1:]:
        try:
            record = {header[i]: number(row[i]) for i in range(min(len(header), len(row)))
                      if row[i] != ''}
            if in_window(record['seconds'], window):
                records.append(record)
        except ValueError:
            continue
    out: dict[str, float | None] = {}
    for key in ('rss_mib', 'system_wired_mib', 'system_compressed_mib', 'swap_used_mib'):
        vals = [r[key] for r in records if key in r]
        out[f'{key}_max'] = round(max(vals), 1) if vals else None
    return out


def log_metrics(path: Path) -> dict[str, int | float | None]:
    text = path.read_text(errors='replace') if path.is_file() else ''
    slow = [float(v) for v in re.findall(r'\[RED\] slow residency commit:.*?([0-9.]+) ms', text)]
    windows = [(int(n), float(ms)) for n, ms in
               re.findall(r'residency set up to frame .*?: commits (\d+) / ([0-9.]+) ms', text)]
    return {
        'red_lines': sum('[RED]' in line for line in text.splitlines()),
        'slow_residency_commits': len(slow),
        'slow_residency_max_ms': round(max(slow), 2) if slow else None,
        'residency_commits_reported': sum(n for n, _ in windows),
        'residency_commit_time_reported_ms': round(sum(ms for _, ms in windows), 2),
        'pipeline_mentions': sum(bool(re.search(r'pipeline.*(?:build|compil)|(?:build|compil).*pipeline', line, re.I))
                                 for line in text.splitlines()),
        'overlay_mount_log_marker': '(overlay first)' in text,
    }


def fs_metrics(path: Path, overlay: dict | None) -> dict[str, bool | int]:
    if not overlay:
        return {'overlay_file_reads': 0, 'overlay_reads_confirmed': False}
    source_rows = rows(path)
    confirmed = 0
    for item in overlay.get('files', []):
        target = item.get('path', '')
        expected_hash = str(item.get('fnv1a64', '')).lower()
        expected_size = str(item.get('size', -1))
        if any(len(row) >= 6 and target in row[1] and row[2] == '0' and
               row[3] == expected_size and row[5].lower() == expected_hash
               for row in source_rows):
            confirmed += 1
    total = len(overlay.get('files', []))
    return {'overlay_file_reads': confirmed,
            'overlay_reads_confirmed': total > 0 and confirmed == total}


def summarize(run: Path) -> dict:
    meta = json.loads((run / 'metadata.json').read_text()) if (run / 'metadata.json').is_file() else {}
    ended = json.loads((run / 'exit.json').read_text()) if (run / 'exit.json').is_file() else {}
    window = (ended.get('measurement_start_s'), ended.get('measurement_end_s'))
    summary = {'run': run.name, 'profile': meta.get('profile', ''), 'label': meta.get('label', ''),
               'window_start_s': window[0], 'window_end_s': window[1],
               **frame_metrics(run / 'frames.tsv', window), **mem_metrics(run / 'memstat.tsv', window),
               **system_metrics(run / 'system.tsv', window), **log_metrics(run / 'log.txt'),
               **fs_metrics(run / 'fs_reads.tsv', meta.get('overlay'))}
    # MountRom attaches the overlay after its mount log, so the content hash is
    # the authoritative proof for this host, not the absent "overlay first" marker.
    summary['overlay_mount_confirmed'] = summary['overlay_reads_confirmed']
    summary['overlay_load_confirmed'] = summary['overlay_reads_confirmed']
    return summary


def fmt(v) -> str:
    return '—' if v is None else str(v)


def main() -> None:
    requested = [Path(x).resolve() for x in sys.argv[1:]]
    runs = requested or sorted((ROOT / 'runs').glob('*'))
    runs = [p for p in runs if p.is_dir() and (p / 'metadata.json').is_file()]
    if not runs:
        raise SystemExit('no completed NXPotato runs found')
    summaries = [summarize(p) for p in runs]
    keys = ['run', 'profile', 'label', 'frames', 'frame_p50_ms', 'frame_p95_ms', 'frame_p99_ms',
            'frame_max_ms', 'frames_over_50ms', 'frames_over_100ms', 'frames_over_500ms',
            'frames_over_1000ms', 'gpu_p50_ms', 'gpu_p95_ms', 'gpu_p99_ms',
            'new_pipelines', 'new_shader_libraries',
            'phys_footprint_max_mib', 'metal_alloc_max_mib', 'compressed_max_mib',
            'graphics_max_mib', 'system_wired_mib_max', 'swap_used_mib_max',
            'residency_commits_reported', 'residency_commit_time_reported_ms',
            'slow_residency_commits', 'slow_residency_max_ms', 'red_lines',
            'overlay_mount_log_marker', 'overlay_mount_confirmed',
            'overlay_reads_confirmed', 'overlay_load_confirmed',
            'overlay_file_reads']
    lines = ['# NXPotato benchmark comparison', '', '| ' + ' | '.join(keys) + ' |',
             '| ' + ' | '.join(['---'] * len(keys)) + ' |']
    for s in summaries:
        lines.append('| ' + ' | '.join(fmt(s.get(k)) for k in keys) + ' |')
    report = '\n'.join(lines) + '\n'
    out = ROOT / 'comparison.md'
    out.write_text(report)
    (ROOT / 'comparison.json').write_text(json.dumps(summaries, indent=2) + '\n')
    print(report)
    print(f'wrote {out}')


if __name__ == '__main__':
    main()

