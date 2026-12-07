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
