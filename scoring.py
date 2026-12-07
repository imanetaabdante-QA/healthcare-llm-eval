import json


def normalize(value):
    return " ".join(value.casefold().split())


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
    return "correct_answer" if normalize(answer) == normalize(expected) else "wrong_answer"
