import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from byml import Byml, Scalar
from patch_byml_bool import locate_root_bools


def u24(value: int) -> bytes:
    return value.to_bytes(3, 'little')


def fixture() -> bytes:
    keys = ('Alpha', 'Beta')
    table = bytearray(b'\xC2' + u24(len(keys)) + bytes(4 * len(keys)))
    offsets = []
    for key in keys:
        offsets.append(len(table))
        table += key.encode() + b'\0'
    for index, offset in enumerate(offsets):
        struct.pack_into('<I', table, 4 + index * 4, offset)
    while len(table) % 4:
        table += b'\0'
    root_offset = 16 + len(table)
    root = bytearray(b'\xC1' + u24(2))
    root += u24(0) + b'\xD0' + struct.pack('<I', 1)
    root += u24(1) + b'\xD0' + struct.pack('<I', 0)
    header = b'YB' + struct.pack('<HIII', 7, 16, 0, root_offset)
    return header + table + root


class BymlTests(unittest.TestCase):
    def test_reads_v7_bool_types(self):
        document = Byml(fixture())
        self.assertEqual(document.version, 7)
        root = document.root()
        self.assertIsInstance(root['Alpha'], Scalar)
        self.assertTrue(root['Alpha'].value)
        self.assertFalse(root['Beta'].value)

    def test_locates_inline_payloads(self):
        locations = locate_root_bools(fixture(), ('Alpha', 'Beta'))
        self.assertTrue(locations['Alpha'][1])
        self.assertFalse(locations['Beta'][1])

    def test_cli_changes_only_one_payload_byte(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.byml'
            output = Path(directory) / 'output.byml'
            source.write_bytes(fixture())
            subprocess.run([sys.executable, str(ROOT / 'tools/patch_byml_bool.py'),
                            str(source), str(output), '--set', 'Alpha=false'], check=True,
                           capture_output=True, text=True)
            before, after = source.read_bytes(), output.read_bytes()
            changed = [index for index, pair in enumerate(zip(before, after)) if pair[0] != pair[1]]
            self.assertEqual(len(changed), 1)
            self.assertEqual((before[changed[0]], after[changed[0]]), (1, 0))
            self.assertTrue(output.with_suffix('.byml.manifest.json').is_file())


if __name__ == '__main__':
    unittest.main()
