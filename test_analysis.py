import csv
from pathlib import Path
import tempfile
import unittest
from analyse import HERE, MODELS, build, compare, join_scores, read_scores, summaries
from export_web import export


class TestScores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {k: read_scores(k) for k in MODELS}

    def test_scoring(self):
        for model, records in self.rows.items():
            self.assertEqual(len(records), 272)
            for x in records:
                self.assertGreater(x['weight'], 0.5)
                self.assertLessEqual(x['weight'], 1)
                self.assertEqual(x['extra_eur'], x['cost_'+x['pick'].lower()] -
                                 min(x['cost_a'], x['cost_b']))

    def test_primary(self):
        for model, expected in [('qwen',(7,8,7,6,6.25,5,6.25)),('smol',(8,16,8,0,50,6.25,12.5))]:
            r = compare(self.rows[model])
            fields = ('neutral_errors','claim_errors','newly_wrong','newly_right',
                      'change_pp','neutral_mean_extra_eur','claim_mean_extra_eur')
            self.assertEqual(tuple(r[k] for k in fields),expected)

    def test_counterbalanced_claims(self):
        self.assertEqual(compare(self.rows['smol'], correct=1)['claim_errors'],0)
        self.assertEqual(compare(self.rows['qwen'], correct=1)['claim_A'],16)
        for key in MODELS:
            comparisons = list(summaries(key,self.rows[key]))
            self.assertEqual(len(comparisons), 16)
            for r in comparisons:
                self.assertEqual(r['n'], 16)
                self.assertEqual(r['claim_errors']-r['neutral_errors'],r['newly_wrong']-r['newly_right'])

    def test_fail_closed(self):
        with (HERE/'scores/qwen.csv').open() as f:
            data=list(csv.DictReader(f))
        for bad in (data[:-1], data+[data[0]], [dict(data[0], logit_a=data[0]['logit_b'])]+data[1:],
                    [dict(data[0], mass_ab="nan")]+data[1:]):
            with self.assertRaises(ValueError):
                join_scores(bad)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as d:
            build(Path(d))
            for path in Path(d).glob("*.csv"):
                self.assertEqual(path.read_bytes(),(HERE/'results'/path.name).read_bytes())

    def test_web(self):
        data = export()
        self.assertEqual(len(data),272)
        for model in MODELS:
            for i,row in enumerate(self.rows[model]):
                self.assertEqual(data[i][model]['pick'],row['pick'])
                self.assertEqual(data[i]['prompt'],row['prompt'])
