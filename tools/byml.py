#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Scalar:
    type_code: int
    type_name: str
    value: object


class Byml:
    NAMES = {0xA0: 'string', 0xA1: 'binary', 0xA2: 'file', 0xD0: 'bool',
             0xD1: 'int32', 0xD2: 'float32', 0xD3: 'uint32', 0xD4: 'int64',
             0xD5: 'uint64', 0xD6: 'float64', 0xFF: 'null'}

    def __init__(self, data: bytes):
        self.data = data
        if len(data) < 16 or data[:2] not in (b'YB', b'BY'):
            raise ValueError('not a BYML/BGYML file')
        self.little = data[:2] == b'YB'
        self.endian = '<' if self.little else '>'
        self.version = self.u16(2)
        self.key_off, self.str_off, self.root_off = self.unpack('III', 4)
        self.keys = self.string_table(self.key_off) if self.key_off else []
        self.strings = self.string_table(self.str_off) if self.str_off else []

    def unpack(self, form: str, off: int):
        size = struct.calcsize(self.endian + form)
        if off < 0 or off + size > len(self.data):
            raise ValueError(f'offset {off:#x} exceeds file')
        return struct.unpack_from(self.endian + form, self.data, off)

    def u16(self, off: int) -> int:
        return self.unpack('H', off)[0]

    def u24(self, off: int) -> int:
        b = self.data[off:off + 3]
        if len(b) != 3:
            raise ValueError('truncated u24')
        return int.from_bytes(b, 'little' if self.little else 'big')

    def u32(self, off: int) -> int:
        return self.unpack('I', off)[0]

    def cstr(self, off: int) -> str:
        end = self.data.find(b'\0', off)
        if end < 0:
            raise ValueError('unterminated string')
        return self.data[off:end].decode('utf-8', errors='strict')

    def string_table(self, off: int) -> list[str]:
        if self.data[off] != 0xC2:
            raise ValueError(f'expected string table at {off:#x}')
        n = self.u24(off + 1)
        return [self.cstr(off + self.u32(off + 4 + i * 4)) for i in range(n)]

    def indirect(self, code: int, off: int) -> Scalar:
        name = self.NAMES.get(code, f'unknown_{code:02x}')
        if code == 0xD4:
            value = self.unpack('q', off)[0]
        elif code == 0xD5:
            value = self.unpack('Q', off)[0]
        elif code == 0xD6:
            value = self.unpack('d', off)[0]
        elif code == 0xA1:
            size = self.u32(off); value = self.data[off + 4:off + 4 + size].hex()
        elif code == 0xA2:
            size, extra = self.unpack('II', off); value = {'extra': extra, 'hex': self.data[off + 8:off + 8 + size].hex()}
        else:
            raise ValueError(f'unsupported indirect type {code:#x}')
        return Scalar(code, name, value)

    def value(self, code: int, raw: int):
        if code in (0xC0, 0xC1):
            return self.node(raw)
        if code == 0xA0:
            return Scalar(code, 'string', self.strings[raw])
        if code == 0xD0:
            return Scalar(code, 'bool', bool(raw))
        if code == 0xD1:
            return Scalar(code, 'int32', struct.unpack(self.endian + 'i', struct.pack(self.endian + 'I', raw))[0])
        if code == 0xD2:
            return Scalar(code, 'float32', struct.unpack(self.endian + 'f', struct.pack(self.endian + 'I', raw))[0])
        if code == 0xD3:
            return Scalar(code, 'uint32', raw)
        if code in (0xD4, 0xD5, 0xD6, 0xA1, 0xA2):
            return self.indirect(code, raw)
        if code == 0xFF:
            return Scalar(code, 'null', None)
        raise ValueError(f'unknown value type {code:#x}')

    def node(self, off: int):
        code = self.data[off]
        n = self.u24(off + 1)
        if code == 0xC0:
            types = self.data[off + 4:off + 4 + n]
            base = (off + 4 + n + 3) & ~3
            return [self.value(types[i], self.u32(base + i * 4)) for i in range(n)]
        if code == 0xC1:
            out = {}
            for i in range(n):
                pos = off + 4 + i * 8
                key_index = self.u24(pos)
                if key_index >= len(self.keys):
                    raise ValueError(f'key index {key_index} out of range')
                out[self.keys[key_index]] = self.value(self.data[pos + 3], self.u32(pos + 4))
            return out
        raise ValueError(f'expected array/dictionary at {off:#x}, got {code:#x}')

    def root(self):
        return self.node(self.root_off)


def plain(value):
    if isinstance(value, Scalar):
        return value.value
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def flatten(value, path='$'):
    if isinstance(value, Scalar):
        yield path, f'0x{value.type_code:02X}', value.type_name, value.value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from flatten(child, f'{path}.{key}')
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from flatten(child, f'{path}[{i}]')


def inspect(src: Path, output: Path | None) -> None:
    if not src.is_file():
        raise SystemExit(f'BYML file not found: {src}')
    doc = Byml(src.read_bytes())
    root = doc.root()
    result = {'path': str(src), 'size': src.stat().st_size, 'magic': 'YB' if doc.little else 'BY',
              'version': doc.version, 'key_count': len(doc.keys),
              'string_count': len(doc.strings), 'data': plain(root)}
    lines = [json.dumps(result, indent=2, ensure_ascii=True), '', 'path\ttype_code\ttype\tvalue']
    for path, code, name, value in flatten(root):
        rendered = json.dumps(value, ensure_ascii=True, separators=(',', ':'))
        lines.append(f'{path}\t{code}\t{name}\t{rendered}')
    text = '\n'.join(lines) + '\n'
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text)
        print(f'wrote {output}')
    else:
        print(text, end='')


def main() -> None:
    ap = argparse.ArgumentParser(description='Inspect one loose BYML/BGYML file')
    ap.add_argument('path', type=Path, help='path to a legally obtained loose BYML/BGYML file')
    ap.add_argument('-o', '--output', type=Path)
    args = ap.parse_args()
    inspect(args.path, args.output)


if __name__ == '__main__':
    main()

