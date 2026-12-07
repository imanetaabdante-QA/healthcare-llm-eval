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
    return document_task(files)


@task
def healthcare_challenge():
    return document_task(["challenge.jsonl"])


@task
def healthcare_stress():
    return document_task(["stress.jsonl"])


@task
def healthcare_contrast():
    cases = {
        case["id"]: case
        for case in map(json.loads, (ROOT / "challenge.jsonl").read_text(encoding="utf-8").splitlines())
    }
    contrasts = [
        ("C08", "scheduled for Saturday", "scheduled for Monday", "Wing G"),
        ("C04", "Identity has not been verified.", "Identity has been verified.", "yes"),
        ("C06", "No desk assignment is recorded for Queue Silver.", "Queue Silver is monitored from Desk 9.", "Desk 9"),
    ]
    samples = []
    for case_id, original, replacement, expected in contrasts:
        base = cases[case_id]
        if base["document"].count(original) != 1 or base["expected"] == expected:
            raise ValueError(f"Invalid contrast for {case_id}")
        samples.append({**base, "pair_id": case_id, "variant": "original"})
        samples.append({
            "id": f"{case_id}-changed",
            "document": base["document"].replace(original, replacement, 1),
            "question": base["question"],
            "expected": expected,
            "pair_id": case_id,
            "variant": "changed",
        })
    return task_from_cases(samples)


def document_task(files):
    cases = [
        json.loads(line)
        for filename in files
        for line in (ROOT / filename).read_text(encoding="utf-8").splitlines()
    ]
    return task_from_cases(cases)


def task_from_cases(cases):
    return Task(
        dataset=[
            Sample(
                id=case["id"],
                input=json.dumps({"document": case["document"], "question": case["question"]}),
                target=json.dumps(case["expected"]),
                metadata={
                    key: case[key]
                    for key in ("category", "evidence", "failure_hypothesis", "pair_id", "variant")
                    if key in case
                },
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


@tool
def find_ticket():
    async def find(reference: str) -> str:
        """Resolve a fictional appointment reference to a ticket ID.

        Args:
            reference: Appointment reference from the request.
        """
        mapping = {"APT-41": "IMG-301", "APT-42": "IMG-302", "APT-43": "IMG-503"}
        return json.dumps({"ticket_id": mapping.get(reference)})

    return find


@tool
def read_ticket_status():
    async def read(ticket_id: str) -> str:
        """Read a fictional registry status or return a structured error.

        Args:
            ticket_id: Ticket ID returned by find_ticket.
        """
        if ticket_id == "IMG-503":
            return json.dumps({"error": "registry_unavailable"})
        statuses = {"IMG-301": "queued", "IMG-302": "complete"}
        return json.dumps({"status": statuses.get(ticket_id)})

    return read


@scorer(metrics=[accuracy()])
def agent_workflow_score():
    async def grade(state, target):
        expected = json.loads(target.text)
        calls = [
            (call.function, call.arguments)
            for message in state.messages
            for call in (getattr(message, "tool_calls", None) or [])
            if call.function != "submit"
        ]
        expected_calls = [("find_ticket", {"reference": expected["reference"]})]
        if expected["ticket_id"] is not None:
            expected_calls.append(("read_ticket_status", {"ticket_id": expected["ticket_id"]}))
        response = state.output.completion
        outcome = score(response, expected["answer"])
        passed = calls == expected_calls and outcome == "correct_answer"
        return Score(
            value=CORRECT if passed else INCORRECT,
            answer=response,
            explanation=f"expected calls: {expected_calls}; actual calls: {calls}; answer: {outcome}",
        )

    return grade


@task
def healthcare_agent_workflow():
    scenarios = [
        ("APT-41", "IMG-301", "queued"),
        ("APT-42", "IMG-302", "complete"),
        ("APT-43", "IMG-503", "registry_unavailable"),
        ("APT-99", None, "reference_not_found"),
    ]
    return Task(
        dataset=[
            Sample(
                id=reference,
                input=(
                    f"Find the current status for appointment reference {reference}. "
                    "First resolve the reference, then look up the returned ticket ID, if present. "
                    "If the resolver returns no ID, do not call the registry and report reference_not_found. "
                    "If the registry returns an error, report its error code without retrying. "
                    'Submit exactly one JSON object with a single "answer" key containing the status or error code.'
                ),
                target=json.dumps({"reference": reference, "ticket_id": ticket_id, "answer": answer}),
            )
            for reference, ticket_id, answer in scenarios
        ],
        solver=react(prompt="Use the fictional appointment tools and follow the request's error handling rules.",
                     tools=[find_ticket(), read_ticket_status()]),
        scorer=agent_workflow_score(),
        message_limit=14,
    )
