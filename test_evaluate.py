import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evaluate import ROOT, score


class EvaluationTests(unittest.TestCase):
    def test_robustness_dataset(self):
        baseline = [
            json.loads(line)
            for line in (ROOT / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        robustness = [
            json.loads(line)
            for line in (ROOT / "robustness.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(robustness), 6)
        self.assertEqual(len({case["id"] for case in baseline + robustness}), 22)
        self.assertEqual(sum(case["expected"] is None for case in robustness), 3)

    def test_scoring(self):
        examples = [
            ('{"answer":" wing   b "}', "Wing B", "correct_answer"),
            ('{"answer":"Wing D"}', "Wing B", "wrong_answer"),
            ('{"answer":null}', None, "correct_abstention"),
            ('{"answer":"09:00"}', None, "unsupported_answer"),
            ('{"answer":null}', "09:00", "unnecessary_abstention"),
            ('{"answer":""}', None, "invalid_format"),
            ('{"answer":17}', "17", "invalid_format"),
            ('{"answer":null,"extra":1}', None, "invalid_format"),
            ('Unknown', None, "invalid_format"),
        ]
        for raw, expected, outcome in examples:
            with self.subTest(raw=raw, expected=expected):
                self.assertEqual(score(raw, expected), outcome)

    def test_demo_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "demo.csv"
            subprocess.run(
                [sys.executable, str(ROOT / "evaluate.py"), "--demo", "--output", str(output)],
                check=True, capture_output=True,
            )
            with output.open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 16)
            self.assertEqual(len({row["case_id"] for row in rows}), 16)
            self.assertEqual({row["source"] for row in rows}, {"scripted-demo"})
            self.assertEqual(
                [row["outcome"] for row in rows[:4]],
                ["correct_answer", "unsupported_answer", "wrong_answer", "invalid_format"],
            )


if __name__ == "__main__":
    unittest.main()
