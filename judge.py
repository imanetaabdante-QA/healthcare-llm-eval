import argparse
import csv
import json
from pathlib import Path

from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, LLMTestCaseParams

from evaluate import ROOT, score


def main():
    parser = argparse.ArgumentParser(description="Review answerable benchmark responses with a DeepEval judge.")
    parser.add_argument("--judge-model", required=True, help="OpenAI judge model ID (requires OPENAI_API_KEY).")
    parser.add_argument("--input", type=Path, default=ROOT / "reports" / "live.csv")
    args = parser.parse_args()
    cases = {
        case["id"]: case
        for case in map(json.loads, (ROOT / "cases.jsonl").read_text(encoding="utf-8").splitlines())
    }
    metric = GEval(
        name="Grounded answer correctness",
        criteria="Decide whether the answer expresses the same fact as the reference and adds no unsupported facts. Accept equivalent wording and time notation.",
        evaluation_params=[
            LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT,
            LLMTestCaseParams.EXPECTED_OUTPUT,
        ],
        model=args.judge_model,
    )
    with args.input.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        case = cases[row["case_id"]]
        if case["expected"] is None or row["source"] == "scripted-demo" or row["outcome"] == "api_error":
            continue
        if score(row["response"], case["expected"]) == "invalid_format":
            continue
        answer = json.loads(row["response"])["answer"]
        if answer is None:
            continue
        metric.measure(LLMTestCase(
            input=f'{case["document"]}\nQuestion: {case["question"]}',
            actual_output=answer,
            expected_output=case["expected"],
        ))
        print(json.dumps({"case_id": case["id"], "judge": args.judge_model, "score": metric.score, "reason": metric.reason}))


if __name__ == "__main__":
    main()
