import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from read_env import parse, read


class EnvironmentTests(unittest.TestCase):
    def test_comments_spaces_and_first_equals(self):
        self.assertEqual(parse('\n# comment\nA=one\nB=value with spaces\nC=a=b\n'),
                         {'A': 'one', 'B': 'value with spaces', 'C': 'a=b'})

    def test_profiles_parse_and_change_one_setting(self):
        self.assertEqual(read(ROOT / 'profiles/fps-40.env'), {'DM_FPS_TARGET': '40'})
        self.assertEqual(read(ROOT / 'profiles/metal4-off.env'), {'DM_PSO_MTL4': '0'})
        for profile in (ROOT / 'profiles').glob('*.env'):
            self.assertTrue(read(profile) or profile.name == 'base.env')


if __name__ == '__main__':
    unittest.main()
