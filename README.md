# Healthcare LLM Evaluation

[![Offline benchmark checks](https://github.com/imanetaabdante-QA/healthcare-llm-eval/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/imanetaabdante-QA/healthcare-llm-eval/actions/workflows/test.yml)

A small Python benchmark for document-grounded question answering on fictional healthcare operations records. It measures whether a model extracts a short answer when the document supports it and abstains when it does not.

## Run locally

Python 3.10+ and the standard library are sufficient.

```powershell
python -m unittest -v
python evaluate.py --demo
```

The demo writes `reports/demo.csv`. It uses scripted responses and makes no network requests. Cases 02–04 deliberately exercise an unsupported answer, an incorrect answer and malformed output.

## Run on a Mistral model

Set `MISTRAL_API_KEY` in your local environment. Then run the command below with a model ID available to your account. The runner sends one request per test case to the [Mistral Chat API](https://docs.mistral.ai/api/endpoint/chat). The default report is `reports/live.csv`.

```powershell
python evaluate.py --model YOUR_MODEL_ID
```

Each row records the case ID, model ID or demo source, expected answer, raw response and outcome. The runner stops at the first API error and preserves the partial report. Use `--output` to keep multiple runs.

## Method and limitations

- The dataset has 16 cases, split evenly between answerable and unanswerable questions. Some pairs share a document to test extraction and abstention separately.
- The scorer requires one JSON key named `answer`. For supported answers, it ignores case and repeated whitespace. For unsupported questions, it requires JSON `null`.
- Exact matching can reject valid paraphrases or alternative time formats. This closed-set benchmark uses short administrative documents and does not measure clinical safety, broader reasoning or performance on real health records.
- The dataset contains fictional administrative records. The scripted demo verifies the scoring pipeline.

## Live result

On 7 December 2026, one run via the Mistral API using `mistral-small-latest` passed **16/16** cases under the benchmark's exact-match rules.

| Metric | Result |
| --- | ---: |
| Format compliance | 16/16 |
| Correct answers on answerable cases | 8/8 |
| Correct abstentions on unanswerable cases | 8/8 |

This result describes one run on a small synthetic dataset. The `latest` alias may resolve to a different model version in future runs.

## Extended evaluation

Install the optional tools with `python -m pip install -r requirements-eval.txt`. The basic benchmark still runs with the standard library.

The Inspect Mistral provider also imports the OpenAI Python SDK. If you installed only Inspect and Mistral's SDK, install `openai>=3.4.0` in the same environment. Inspect still uses `MISTRAL_API_KEY` for the Mistral runs below.

| Evaluation | Purpose |
| --- | --- |
| Inspect baseline | Apply the same deterministic scoring rule to the 16 original cases. |
| Inspect robustness | Add six cases with distractors, corrections and paraphrased questions. |
| Inspect agent | Check the agent called the fictional registry with the requested ID and returned the right status or abstained. |
| DeepEval G-Eval | Review semantic correctness on answerable cases from the CSV with a separate judge. |
| GitHub Actions | Run the standard-library tests and scripted demo without API credentials. |

```powershell
inspect eval inspect_tasks.py@healthcare --model mistral/mistral-small-latest -T robustness=true
inspect eval inspect_tasks.py@healthcare_agent --model mistral/mistral-small-latest
inspect view
```

Set `MISTRAL_API_KEY` locally before the Inspect runs. Repeat the same task with another supported model ID to compare outcomes without changing the dataset or scorer. Inspect uses its own prompt delivery and output settings, so compare those before interpreting differences with the original CSV baseline.

For the optional semantic review, set `OPENAI_API_KEY` locally and run `python judge.py --judge-model YOUR_OPENAI_MODEL_ID`. This makes separate billed requests. Compare the judge's reasons with your own annotations, especially for equivalent wording and unsupported additions. The deterministic check remains responsible for formatting and abstention.

### Inspect robustness result

On 7 December 2026, `mistral/mistral-small-latest` passed **21/22** cases in Inspect (**15/16** original cases and **6/6** new robustness cases). Case `08` correctly chose to abstain but returned the JSON inside a Markdown code fence. The strict JSON scorer recorded `invalid_format`. This was a response-format failure, not an incorrect answer about the document.

The original Python runner requested JSON response mode. The Inspect run used prompt instructions for JSON. Keep that configuration difference in mind when comparing the two scores.

The DeepEval live run is pending.

### Harder document challenge

Run `./run-inspect.ps1 -Challenge` in PowerShell to evaluate eight separate cases covering longer administrative notes, negation, exceptions and multi-hop questions. The script prompts for the Mistral key without echoing it. Each case carries evidence spans and a failure hypothesis in the Inspect log. See [Failure analysis](FAILURE_ANALYSIS.md) for the observed failure and the follow-up hypotheses.

To run the same cases with the standard-library Mistral runner and API-level JSON mode, use `python evaluate.py --model YOUR_MODEL_ID --suite challenge`. This writes a separate `reports/live-challenge.csv`.

On 7 December 2026, `mistral/mistral-small-latest` scored **8/8** on this suite in one Inspect run. This result is separate from the 21/22 robustness run above.

Run `./run-inspect.ps1 -Contrast` for three pairs that change one fact while keeping each question fixed. Mistral Small passed **3/3 pairs (6/6 cases)** in one run. A pair counts as correct only when both answers pass. See the [paired follow-up](FAILURE_ANALYSIS.md#paired-follow-up--7-december-2026) for the observed responses.

### Stress suite

Run `./run-inspect.ps1 -Stress` for eight document cases covering scoped revisions, long-context distractors, nested exceptions, source precedence, and multi-step routing with missing links. Each sample records its evidence and predicted failure mode. On 7 December 2026, `mistral/mistral-small-latest` passed **8/8** in one Inspect run. See the [failure analysis](FAILURE_ANALYSIS.md) for what this run does and does not establish.

Ministral 3B scored **0/8** on the same suite under strict JSON validation and **7/8** in a diagnostic re-score after removing its Markdown fences. The remaining error was an unsupported location in S02. See the [comparison and hypotheses](FAILURE_ANALYSIS.md#stress-suite-comparison--7-december-2026).

### Agent workflow

Run `./run-inspect.ps1 -Agent` to test four fictional appointments. The agent must resolve an appointment reference before querying the registry with the returned ID. Two cases return a status, one returns a terminal registry error, and one has no ticket ID. The scorer checks the exact tool sequence and arguments as well as the final JSON.

On 7 December 2026, `mistral-small-latest` produced **4/4 correct tool traces** but scored **0/4 end to end** because every final response violated the required JSON schema. The agent used the right registry IDs, did not retry the terminal error, and did not query the registry for the unknown reference. See the [agent failure analysis](FAILURE_ANALYSIS.md#agent-workflow--7-december-2026).

**Design decision.** Keep strict end-to-end scoring because the downstream consumer requires a raw JSON object with exactly one key, `answer`. Case 08 returned the right object inside a Markdown fence. The agent returned a different key or plain text, so fence removal alone would recover none of the four agent cases. Report tool-trace correctness separately to identify which part of the workflow failed.
