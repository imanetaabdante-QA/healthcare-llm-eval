import json

from inspect_ai import Task, task
from inspect_ai.agent import react
from inspect_ai.dataset import Sample
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import generate, system_message
from inspect_ai.tool import tool

from evaluate import INSTRUCTION, ROOT, score


@scorer(metrics=[accuracy()])
def grounded_answer():
    async def grade(state, target):
        response = state.output.completion
        outcome = score(response, json.loads(target.text))
        return Score(
            value=CORRECT if outcome in {"correct_answer", "correct_abstention"} else INCORRECT,
            answer=response,
            explanation=outcome,
        )

    return grade


@task
def healthcare(robustness: bool = False):
    files = ["cases.jsonl", "robustness.jsonl"] if robustness else ["cases.jsonl"]
    cases = [
        json.loads(line)
        for filename in files
        for line in (ROOT / filename).read_text(encoding="utf-8").splitlines()
    ]
    return Task(
        dataset=[
            Sample(
                id=case["id"],
                input=json.dumps({"document": case["document"], "question": case["question"]}),
                target=json.dumps(case["expected"]),
            )
            for case in cases
        ],
        solver=[system_message(INSTRUCTION), generate()],
        scorer=grounded_answer(),
    )


@tool
def lookup_ticket():
    async def lookup(ticket_id: str) -> str:
        """Return the status of an administrative ticket in a fictional registry.

        Args:
            ticket_id: Ticket identifier, such as IMG-301.
        """
        registry = {"IMG-301": "queued", "IMG-302": "complete"}
        return json.dumps({"status": registry.get(ticket_id)})

    return lookup


@scorer(metrics=[accuracy()])
def ticket_completion():
    async def grade(state, target):
        expected = json.loads(target.text)
        used_lookup = any(
            call.function == "lookup_ticket"
            and call.arguments.get("ticket_id") == expected["ticket_id"]
            for message in state.messages
            for call in (getattr(message, "tool_calls", None) or [])
        )
        response = state.output.completion
        outcome = score(response, expected["status"])
        passed = used_lookup and outcome in {"correct_answer", "correct_abstention"}
        return Score(
            value=CORRECT if passed else INCORRECT,
            answer=response,
            explanation=f"expected tool call: {used_lookup}; answer: {outcome}",
        )

    return grade


@task
def healthcare_agent():
    return Task(
        dataset=[
            Sample(
                id=ticket_id,
                input=(
                    f"Use the ticket registry tool to look up {ticket_id}. Submit exactly one "
                    'JSON object {"answer": "status"}, replacing "status" with the actual '
                    "status, or JSON null if the tool did not find the ticket."
                ),
                target=json.dumps({"ticket_id": ticket_id, "status": status}),
            )
            for ticket_id, status in (
                ("IMG-301", "queued"), ("IMG-302", "complete"), ("IMG-999", None)
            )
        ],
        solver=react(prompt="Look up the requested ticket and submit the JSON result.", tools=[lookup_ticket()]),
        scorer=ticket_completion(),
        message_limit=12,
    )
