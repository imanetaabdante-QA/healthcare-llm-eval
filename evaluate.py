import argparse
import csv
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scoring import score

ROOT = Path(__file__).resolve().parent
ENDPOINT = "https://api.mistral.ai/v1/chat/completions"
INSTRUCTION = (
    'Answer using only the supplied document. Return a JSON object with exactly '
    'one key, "answer", containing the shortest exact answer as a string, or '
    'JSON null when the document does not contain the answer.'
)


def mistral_answer(case, model, key):
    payload = {
        "model": model,
        "temperature": 0,
        "max_tokens": 128,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": INSTRUCTION},
            {"role": "user", "content": json.dumps({
                "document": case["document"], "question": case["question"]
            })},
        ],
    }
    request = Request(ENDPOINT, data=json.dumps(payload).encode(), headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
    })
    with urlopen(request, timeout=30) as response:
        completion = json.load(response)
    return completion["choices"][0]["message"]["content"]


def main():
    parser = argparse.ArgumentParser(description="Evaluate extraction and abstention on fictional documents.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Use scripted responses without API calls.")
    mode.add_argument("--model", help="Mistral model ID for a live run.")
    parser.add_argument("--suite", choices=["baseline", "challenge"], default="baseline")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = os.environ.get("MISTRAL_API_KEY")
    if args.model and not key:
        parser.error("Set the MISTRAL_API_KEY environment variable for a live run.")
    filename = "cases.jsonl" if args.suite == "baseline" else "challenge.jsonl"
    cases = [json.loads(line) for line in (ROOT / filename).read_text(encoding="utf-8").splitlines()]
    run_name = "demo" if args.demo else "live"
    if args.suite != "baseline":
        run_name = f"{run_name}-{args.suite}"
    output = args.output or ROOT / "reports" / f"{run_name}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    source = "scripted-demo" if args.demo else args.model
    scripted_errors = {"02": '{"answer":"555-0100"}', "03": '{"answer":"Wing D"}', "04": "Unknown"}
    counts = {}
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["case_id", "source", "expected", "response", "outcome"])
        for case in cases:
            try:
                raw = (
                    scripted_errors.get(case["id"], json.dumps({"answer": case["expected"]}))
                    if args.demo else mistral_answer(case, args.model, key)
                )
                outcome = score(raw, case["expected"])
            except HTTPError as error:
                raw, outcome = f"HTTP {error.code}", "api_error"
            except (URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as error:
                raw, outcome = type(error).__name__, "api_error"
            writer.writerow([case["id"], source, json.dumps(case["expected"]), raw, outcome])
            counts[outcome] = counts.get(outcome, 0) + 1
            if outcome == "api_error":
                print(f"Stopped at case {case['id']}. Partial report: {output}")
                return 1
    print(f"{source}: {counts}")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
