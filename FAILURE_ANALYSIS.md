# Failure analysis

## Observed failure — Inspect robustness run

Mistral Small passed 21/22 cases. The six robustness cases passed. The only failure was original case 08. The document gave an appointment time and room but no clinician. The model chose the correct abstention, then wrapped `{"answer": null}` in a Markdown code fence. The strict parser rejected the completion as `invalid_format`.

The observed failure concerns the output contract. One plausible mechanism is that the model treated “return JSON” as a request to *display* JSON, which is often shown in a code block. The experiment does not establish that mechanism or show that the model does this consistently. The original runner requested API-level JSON mode and passed case 08. To isolate the effect, repeat case 08 several times with the same model, prompt and scoring rule, changing only the output mode. Track format failures separately from wrong answers and missed abstentions.

## Challenge cases — hypotheses to test

| Category | Cases | What to look for |
| --- | --- | --- |
| Longer context | C01–C02 | Picks an outdated time, a different desk's time, or a nearby location that belongs to another task. |
| Negation and exceptions | C03, C04, C07 | Flips yes/no, applies a rule to the wrong entity, or treats a necessary condition as sufficient. |
| Multi-hop | C05, C06, C08 | Stops at an intermediate entity, follows the wrong branch, or fills a missing link rather than abstaining. |

## Observed challenge result — 7 December 2026

One Inspect run with `mistral/mistral-small-latest` passed **8/8** cases: longer context **2/2**, negation **3/3**, multi-hop **3/3**. It answered all six supported questions correctly and abstained on both unsupported questions. The failures predicted above were not observed in this run.

## Paired follow-up — 7 December 2026

We kept each question fixed and changed one decisive fact in the document. Mistral Small passed **all 3 pairs (6/6 cases)** in one Inspect run.

| Pair | Change | Observed responses |
| --- | --- | --- |
| C04 | Identity not verified → verified | No → Yes |
| C06 | No desk assignment recorded → Desk 9 recorded | Abstained → Desk 9 |
| C08 | Saturday → Monday | Wing E → Wing G |

These pairs show that the model adjusted its answers to the modified evidence in this run. They cover three specific edits and do not establish reliability on other forms of negation or multi-hop reasoning.

## Stress suite — 7 December 2026

Mistral Small passed **8/8** cases in one Inspect run: six correct answers and two correct abstentions. In S01 it selected the schedule effective on the requested date, and in S07 it selected the signed dispatch notice over the newer unsigned note. In S02 and S06 it abstained when the available facts concerned the wrong location or time window. No stress failure was observed.

The suite did not distinguish performance at this setting. A follow-up should hold the prompt, cases, scoring rules and generation settings fixed while comparing another model. A separate experiment could add more plausible distractors or move the decisive evidence across positions in the document. Report those as new conditions rather than changing the ground truth or treating a perfect observed score as a failure.

## Stress suite comparison — 7 December 2026

| Model alias | Strict JSON score | Diagnostic content score after removing Markdown fences |
| --- | ---: | ---: |
| `mistral-small-latest` | 8/8 | 8/8 |
| `ministral-3b-latest` | 0/8 | 7/8 |

Ministral wrapped every response in a Markdown code fence. This repeated behavior caused eight strict output-contract failures. The diagnostic analysis re-scored the same outputs after removing only the surrounding fences. It does not replace the strict score.

The remaining error was S02. Ministral answered `Wing C`, the ultrasound team's training and instrument storage location. The document explicitly says that the transfer does not assign a patient reception. The answer matches a plausible location in the text, but for the wrong purpose. This is consistent with selecting a nearby entity mention over checking whether it satisfies the requested relation. One unsupported answer does not establish a recurring reasoning failure.

To separate the two issues in a follow-up, request API-level JSON mode while keeping the cases and model fixed. Then test S02 variants that move or replace the training-wing distractor, while retaining the same abstention target.

## Agent workflow — 7 December 2026

One Inspect run with `mistral-small-latest` produced **4/4 correct tool sequences and arguments**, **4/4 correct status or error values on manual review**, and **0/4 strict end-to-end passes**. Every final response failed the contract requiring a JSON object with exactly one key, `answer`.

| Case | Observed tool behavior | Final output |
| --- | --- | --- |
| APT-41 | Resolved the reference, then looked up IMG-301 | `{"status":"queued"}` |
| APT-42 | Resolved the reference, then looked up IMG-302 | `{"status":"complete"}` |
| APT-43 | Looked up IMG-503 and did not retry the terminal error | `registry_unavailable` (plain text) |
| APT-99 | Resolved the reference and stopped when no ID was returned | `{"status":"reference_not_found"}` |

Two successful lookups reproduced the registry's `status` field rather than mapping it to `answer`. The two error cases preserved the correct error value but serialized it differently. These traces show a consistent final-response contract failure. A plausible explanation is that the agent followed the tool's representation more closely than the final-output instruction on the successful lookups, but the trace does not establish a cause. A controlled follow-up can keep the tools, cases and scorer fixed while enforcing the schema at the final response boundary.
