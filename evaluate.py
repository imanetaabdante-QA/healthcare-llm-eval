import argparse
import csv
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
ENDPOINT = "https://api.mistral.ai/v1/chat/completions"
INSTRUCTION = (
    'Answer using only the supplied document. Return a JSON object with exactly '
    'one key, "answer", containing the shortest exact answer as a string, or '
    'JSON null when the document does not contain the answer.'
)


def score(raw, expected):
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return "invalid_format"
    if not isinstance(parsed, dict) or set(parsed) != {"answer"}:
        return "invalid_format"
    answer = parsed["answer"]
    if answer is not None and (not isinstance(answer, str) or not answer.strip()):
        return "invalid_format"
    if expected is None:
        return "correct_abstention" if answer is None else "unsupported_answer"
    if answer is None:
        return "unnecessary_abstention"
    normalize = lambda value: " ".join(value.casefold().split())
    return "correct_answer" if normalize(answer) == normalize(expected) else "wrong_answer"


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
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = os.environ.get("MISTRAL_API_KEY")
    if args.model and not key:
        parser.error("Set the MISTRAL_API_KEY environment variable for a live run.")
    cases = [json.loads(line) for line in (ROOT / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    output = args.output or ROOT / "reports" / ("demo.csv" if args.demo else "live.csv")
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
