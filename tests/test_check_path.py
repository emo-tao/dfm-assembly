import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_path import check, sweep

EXAMPLE = ROOT / "examples" / "drawer.json"


def through_cube(start, end):
    # Both cubes have side 2. Relative contact is at distance 2 along any axis
    # if the other coordinates are within the closed bounds.
    return sweep(start, end, [2] * 3, [-1] * 3, [1] * 3)


class ContinuousPath(unittest.TestCase):
    def test_diagonal_with_different_limiting_axes(self):
        hit = through_cube([-4, -6, 0], [4, 2, 0])
        self.assertEqual(hit["overlap"], "(1/2, 3/4)")
        self.assertEqual(hit["contact"], ["1/2", "3/4"])
        self.assertEqual(through_cube([4, 2, 0], [-4, -6, 0])["overlap"], "(1/4, 1/2)")

    def test_grazing_corner(self):
        hit = through_cube([-3, -1, 0], [-1, -3, 0])
        self.assertEqual(hit, {"state": "contact", "contact": ["1/2"]})

    def test_skimming_a_face(self):
        hit = through_cube([-4, 2, 0], [4, 2, 0])
        self.assertEqual(hit, {"state": "contact", "contact": ["[1/4, 3/4]"]})

    def test_stationary(self):
        self.assertEqual(through_cube([0] * 3, [0] * 3)["overlap"], "[0, 1]")
        self.assertEqual(through_cube([2] * 3, [2] * 3)["contact"], ["[0, 1]"])
        self.assertEqual(through_cube([3] * 3, [3] * 3)["state"], "clear")

    def test_endpoint_inclusion(self):
        self.assertEqual(through_cube([0, 0, 0], [4, 0, 0])["overlap"], "[0, 1/2)")
        self.assertEqual(through_cube([-4, 0, 0], [0, 0, 0])["overlap"], "(1/2, 1]")
        self.assertEqual(through_cube([2, 0, 0], [4, 0, 0])["contact"], ["0"])
        self.assertEqual(through_cube([-4, 0, 0], [-2, 0, 0])["contact"], ["1"])
        self.assertEqual(through_cube([-2, 0, 0], [2, 0, 0])["overlap"], "(0, 1)")

    def test_misses(self):
        for start, end in [([-8, 0, 0], [-5, 0, 0]), ([-3, 3, 0], [3, 3, 0]),
                           ([-6, 0, 0], [0, 6, 0])]:
            self.assertEqual(through_cube(start, end)["state"], "clear")


class Scene(unittest.TestCase):
    def test_decimal_boundary(self):
        data = {"unit": "mm", "boxes": {"wall": [[0.3, 0, 0], [1, 1, 1]]},
                "moves": [{"name": "push", "size": [0.4, 1, 1], "start": [0, 0, 0],
                           "end": [0.1, 0, 0], "against": ["wall"]}]}
        row, = check(json.dumps(data))
        self.assertEqual(row["state"], "contact")
        self.assertEqual(row["contact"], ["1"])

    def test_invalid_input(self):
        sample = EXAMPLE.read_text(encoding="utf-8")
        for before, after in [
            ('"mm"', '"inch"'), ('"mm"', '"mm","unit":"mm"'), ('"against"', '"missing"'),
            ('["托板"]', '["不存在"]'), ('["托板"]', '[]'), ('["托板"]', '["托板", "托板"]'),
            ('24, 40', '24, -1'), ('24, 40', '24, true'), ('24, 40', '24, NaN'),
            ('140, 32, 2', '140, 32, 0'),
        ]:
            with self.subTest(replacement=after), self.assertRaises(ValueError):
                check(sample.replace(before, after, 1))

    def test_drawer_cli(self):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts" / "check_path.py"),
             str(EXAMPLE), "--json"], check=True, capture_output=True, encoding="utf-8")
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 8)
        self.assertEqual([row["overlap"] for row in rows if row["state"] == "overlap"],
                         ["(3/10, 11/20)", "(3/25, 3/5)"])
        self.assertEqual(rows[0]["contact"], ["[0, 1]"])
        self.assertEqual(rows[-1]["contact"], ["0"])


if __name__ == "__main__":
    unittest.main()
