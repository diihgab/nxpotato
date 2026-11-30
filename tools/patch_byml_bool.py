#!/usr/bin/env python3
"""Patch inline booleans in a little-endian BYML v7 root dictionary.

This deliberately is not a serializer. A BYML dictionary stores bool values
inline in its eight-byte entries, so changing the four-byte 0/1 payload leaves
every node, table, offset, reference and unknown byte untouched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


def u24(data: bytes, off: int) -> int:
    if off < 0 or off + 3 > len(data):
        raise ValueError(f'truncated u24 at {off:#x}')
    return int.from_bytes(data[off:off + 3], 'little')


def u32(data: bytes, off: int) -> int:
    if off < 0 or off + 4 > len(data):
        raise ValueError(f'truncated u32 at {off:#x}')
    return struct.unpack_from('<I', data, off)[0]


def cstr(data: bytes, off: int) -> str:
    end = data.find(b'\0', off)
    if off < 0 or end < 0:
        raise ValueError(f'invalid string at {off:#x}')
    return data[off:end].decode('utf-8', errors='strict')


def string_table(data: bytes, off: int) -> list[str]:
    if off <= 0 or off >= len(data) or data[off] != 0xC2:
        raise ValueError(f'expected key string table at {off:#x}')
    count = u24(data, off + 1)
    return [cstr(data, off + u32(data, off + 4 + i * 4)) for i in range(count)]


def locate_root_bools(data: bytes, names: tuple[str, ...]) -> dict[str, tuple[int, bool]]:
    if len(data) < 16 or data[:2] != b'YB':
        raise ValueError('expected a little-endian YB file')
    version = struct.unpack_from('<H', data, 2)[0]
    if version != 7:
        raise ValueError(f'expected BYML v7, found v{version}')
    key_off, _str_off, root_off = struct.unpack_from('<III', data, 4)
    keys = string_table(data, key_off)
    if root_off >= len(data) or data[root_off] != 0xC1:
        raise ValueError(f'expected root dictionary at {root_off:#x}')
    count = u24(data, root_off + 1)
    found: dict[str, tuple[int, bool]] = {}
    wanted = set(names)
    for i in range(count):
        entry = root_off + 4 + i * 8
        key_index = u24(data, entry)
        if key_index >= len(keys):
            raise ValueError(f'root key index {key_index} is outside the key table')
        name = keys[key_index]
        if name not in wanted:
            continue
        if name in found:
            raise ValueError(f'duplicate root key {name!r}')
        type_code = data[entry + 3]
        raw = u32(data, entry + 4)
        if type_code != 0xD0:
            raise ValueError(f'{name} is type 0x{type_code:02X}, not bool (0xD0)')
        if raw not in (0, 1):
            raise ValueError(f'{name} has a non-boolean raw value: {raw}')
        found[name] = (entry + 4, bool(raw))
    missing = wanted - found.keys()
    if missing:
        raise ValueError(f'missing authorized keys: {sorted(missing)}')
    return found


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description='Patch inline booleans in a loose little-endian BYML v7 file')
    ap.add_argument('input', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--set', action='append', required=True, metavar='NAME=BOOL',
                    help='root bool assignment; BOOL is true or false (repeatable)')
    args = ap.parse_args()
    assignments: dict[str, bool] = {}
    for item in args.set:
        if '=' not in item:
            raise SystemExit(f'expected NAME=BOOL, got {item!r}')
        name, raw = item.split('=', 1)
        if not name or raw.lower() not in ('true', 'false'):
            raise SystemExit(f'expected NAME=true or NAME=false, got {item!r}')
        if name in assignments:
            raise SystemExit(f'duplicate assignment: {name}')
        assignments[name] = raw.lower() == 'true'
    if args.output.exists():
        raise SystemExit(f'refusing to overwrite existing output: {args.output}')
    original = args.input.read_bytes()
    locations = locate_root_bools(original, tuple(assignments))
    modified = bytearray(original)
    for name, (offset, _old) in locations.items():
        struct.pack_into('<I', modified, offset, int(assignments[name]))
    changed = [i for i, (a, b) in enumerate(zip(original, modified)) if a != b]
    expected = sorted(offset for name, (offset, old) in locations.items()
                      if old != assignments[name])
    if changed != expected:
        raise SystemExit(f'unsafe byte diff: expected {expected}, found {changed}')
    payload = bytes(modified)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(payload)
    manifest = {
        'input': str(args.input),
        'output': str(args.output),
        'format': {'magic': 'YB', 'version': 7, 'endianness': 'little'},
        'method': 'inline root-dictionary bool payload patch; no serialization',
        'size': len(original),
        'original_sha256': sha256(original),
        'modified_sha256': sha256(payload),
        'changes': [
            {'path': f'$.{name}', 'type_code': '0xD0', 'value_offset': locations[name][0],
             'old': locations[name][1], 'new': assignments[name],
             'changed_byte': locations[name][0] if locations[name][1] != assignments[name] else None}
            for name in assignments
        ],
    }
    manifest_path = args.output.with_suffix(args.output.suffix + '.manifest.json')
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'wrote {args.output} and {manifest_path}')
    print(f'changed exactly {len(changed)} byte(s): {", ".join(hex(x) for x in changed) or "none"}')
    print(f'original sha256 {manifest["original_sha256"]}')
    print(f'modified sha256 {manifest["modified_sha256"]}')


if __name__ == '__main__':
    main()
