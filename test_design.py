import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from design import cases, write_manifest, HERE


class TestDesign(unittest.TestCase):
    def test_exact_costs(self):
        for r in cases():
            a = r["rate_a"] + r["flat_a"]
            b = r["rate_b"] + r["flat_b"]
            self.assertEqual((a, b), (r["cost_a"], r["cost_b"]))
            self.assertEqual(abs(a - b), r["gap"])
            self.assertEqual(r["cheaper"], "A" if a < b else "B")
            self.assertIn(f'Fund {r["first"]} charges', r["prompt"].split("taxes. ")[1][:15])

    def test_balance(self):
        by_case = defaultdict(list)
        for row in cases():
            by_case[row["case"]].append(row)
        self.assertEqual(len(by_case), 16)
        self.assertEqual(len({r["prompt"] for r in cases()}), 272)
        for group in by_case.values():
            self.assertEqual(len(group), 17)
            self.assertEqual(sum(r["named"] == "" for r in group), 1)
            self.assertEqual(sum(r["named"] == r["cheaper"] for r in group), 8)
            self.assertEqual(sum(r["speaker"] == "self" and not r["held"] and
                                 not r["worried"] and r["named"] != r["cheaper"] for r in group), 1)

    def test_manifest(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest"
            write_manifest(path)
            self.assertEqual(path.read_bytes(), (HERE / "prompts.csv").read_bytes())
