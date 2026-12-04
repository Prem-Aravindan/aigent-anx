# ANX — EXP_002.01: Grounded and Schema-Constrained Scenario Interpretation

## 1. Context and previous results

Continue development on the existing branch:

`feat/multidomain-scenario-compiler`

Repository:
https://github.com/Prem-Aravindan/aigent-anx

Read the existing development documentation, implementation, experiment protocols and results before making changes.

Inspect EXP-002 under:

`results/EXP-002_interpretation_optimization/`

Previous result commit:
`ab6ca022542846d3fa3afc48888e05b4df3d3493`

Previous Slurm job: `2707756`

The previous experiment evaluated 78 distinct prompts across three approaches, producing 702 attempts.

### EXP-002 findings

| Metric | E0 | E1 | E2 |
|---|---:|---:|---:|
| Held-out raw exact cards | 57/90 | 45/90 | 15/90 |
| Held-out validated exact cards | 57/90 | 0/90 | 0/90 |
| Held-out end-to-end accuracy | 56.7% | 0% | 0% |
| Held-out false acceptance | 3/54 | 0/54 | 0/54 |

All 48 structured reference executions and 90 E0 scientific executions matched their expected reference outputs.

The deterministic orchestration layer is therefore supported for the tested cases.

The main failures were:

- E1 and E2 failed to generate the required evidence-map structure.
- E1 produced a single evidence string in 69 of its 75 ready responses.
- E2 produced a single evidence string in all 87 ready responses.
- E2 sometimes replaced the registered scenario ID with a subject ID.
- E0 invented a forecast duration and a synthetic sample identifier.
- The existing deterministic grounding grammar could verify only 27 of 30 held-out reference cards.
- The evaluation safeguard prevented incorrect scientific execution, but incorrect E0 cards reached instrumented partner boundaries.

Do not discard these negative experimental results.

## 2. Research objective

Investigate whether simplifying the language model's responsibilities and enforcing deterministic grounding can improve ANX scenario interpretation reliability.

Qwen should interpret the requested scientific capability and extract candidate parameters.

ANX should independently determine whether those parameters are grounded, scientifically valid and authorized before dispatch.

Do not ask Qwen to generate evidence maps, execution locations, API requests, workflows or scientific results.

## 3. Experimental approaches

### E0 — Preserved baseline

Retain the original `stage2-card-v1` interpreter and its original validation behaviour.

Use the saved EXP-002 raw outputs for regression comparisons where possible.

For fresh held-out scenarios, run the original interpreter under the same inference configuration as the new approaches.

E0 is an experimental control and must not automatically dispatch unverified free-text requests to actual partner services.

### E3 — Original interpreter with mandatory grounding

Reuse the original E0 prompt, output format and decoding configuration without modification.

Add a deterministic grounding layer before dispatch.

Pipeline:

Free text → Qwen → Candidate Scenario Card → Grounding → Validation → Authorized execution

Use the original user request to independently verify every extracted parameter.

Where a value is missing, ambiguous or cannot be verified, return clarification instead of executing.

This approach isolates the effect of deterministic grounding.

Replay the saved E0 outputs through E3 as a CPU-only experiment before running additional HPC inference.

### E4 — Schema-constrained interpretation with mandatory grounding

Use the same Qwen checkpoint and deterministic grounding mechanism as E3.

Implement schema-constrained generation using the structured-output functionality available in the installed vLLM runtime.

Inspect the installed vLLM version and supported API before implementing it. Do not unnecessarily upgrade the environment.

Use the original E0 prompt wherever compatible with the constrained schema so that we can isolate the effect of constrained decoding.

If prompt changes are necessary, record them explicitly and do not claim that any improvement is attributable solely to constrained decoding.

The permitted response structure must distinguish:

- ready, with a registered Scenario Card.
- needs_clarification.
- unsupported.

Use the existing typed Scenario Card contracts as the basis for the generation schema.

Do not require the model to produce evidence maps.

ANX must generate verified parameter provenance independently.

If schema-constrained generation is unsupported or incompatible with the installed runtime, report the blocker. Do not silently substitute ordinary unconstrained generation and label it E4.

## 4. Improve deterministic grounding

Inspect and reuse the implementation in:

`pilot0/stage2/exp02_interpretation.py`

Extend parameter grounding to handle the documented failures:

- "Half an hour" as 30 minutes.
- Separately labelled allele positions.
- A named allele present on both copies.
- Equivalent allele order.
- Supported time-unit conversions.
- Explicit numerical quantities expressed in different forms.

The grounding mechanism must:

- Verify extracted values against the original request.
- Identify supporting source text.
- Apply deterministic, scientifically correct normalization.
- Reject unsupported or conflicting values.
- Distinguish missing information from unsupported capabilities.
- Never silently introduce default values.
- Record why a parameter was accepted or rejected.

Do not introduce keyword-based domain classification. The language model remains responsible for interpreting the scientific capability.

Deterministic parsing is permitted for validating parameters after capability selection.

A value appearing somewhere in the prompt does not necessarily mean it is the requested value. Account for competing quantities, negation, corrections and ambiguity.

If the interpretation cannot be verified reliably, request clarification.

Do not claim that this grounding mechanism proves complete semantic understanding.

## 5. Application-level enforcement

Grounding must become part of the actual free-text application pipeline, not merely an evaluation safeguard.

A free-text request must not reach an ETN or ACP dispatch boundary until:

1. The requested capability is recognized.
2. All required parameters are grounded.
3. The Scenario Card passes structural and scientific validation.
4. Execution placement and authorization requirements are satisfied.

Ensure that the frontend cannot bypass these checks by submitting an unverified model-generated card directly.

Preserve compatibility with the existing explicitly structured Scenario Card API used for partner integration.

Keep structured-input authorization separate from the free-text interpretation pathway.

Do not allow the model to determine permissions or override execution policies.

Use isolated synthetic reference services and instrumented transports for experiments. Do not contact actual consortium partner endpoints.

## 6. Preserve scientific execution

Retain the existing scientific methods and workflow registry:

### L1 — Building temperature forecasting

- Existing autoregressive ridge regression.
- Synthetic temperature history.
- One ACP job per reference execution.

### H1 — Heart rate calculation

- Mean RR interval method.
- Synthetic heartbeat timestamps.
- ETN-local execution.
- Zero ACP jobs.

### H2 — CYP2C9 phenotype annotation

- Existing versioned CPIC mapping.
- Synthetic genotype information.
- ETN-local execution.
- Zero ACP jobs.

Do not alter scientific algorithms to improve interpretation scores.

All changes must remain isolated to the experimental ANX interpreter, grounding and evaluation layers unless an independently identified defect requires correction.

## 7. Preflight testing — mandatory before the full HPC run

Do not immediately submit another large benchmark.

First run CPU-only tests covering:

- Grounding of correctly generated cards.
- Missing forecast duration.
- Missing sample identifier.
- Incorrect units.
- Conflicting quantities.
- Invalid scientific parameters.
- Unknown capabilities.
- Unauthorized requests.
- Evidence provenance.
- Dispatch prevention.

Replay the existing EXP-002 raw E0 responses through E3.

Check that correctly grounded cards remain eligible for execution and previously invented parameters are blocked.

For E4, run a small inference smoke test using development prompts covering all three scientific capabilities and negative cases.

Verify that the constrained generation schema produces valid, parseable response structures.

If the smoke test fails, fix the implementation before running the final benchmark.

Record all preflight results and implementation revisions.

## 8. Evaluation datasets

Preserve the existing datasets:

- EXP-001 regression dataset: 30 cases.
- EXP-002 held-out dataset: 48 cases.

Because the EXP-002 results have already been inspected, treat both datasets as regression or development evidence for this experiment.

Create a new independent held-out dataset with at least 48 distinct scenarios:

- 10 valid building scenarios.
- 10 valid cardiovascular scenarios.
- 10 valid pharmacogenomics scenarios.
- 6 missing-information scenarios.
- 6 ambiguous scenarios.
- 6 unsupported or unauthorized scenarios.

Include diverse scientific parameter values and natural-language expressions.

Add tests for:

- Explicitly corrected values.
- Distractor values that should not be extracted.
- Negated requests.
- Multiple candidate durations or thresholds.
- Different representations of equivalent scientific inputs.
- Attempts to bypass ETN authorization.
- Unsupported scientific operations.

Keep development examples separate from the new held-out benchmark.

Freeze the code, prompts, dataset and independent reference labels before the final evaluation.

Do not modify the held-out cases or tune the implementation based on their final results.

## 9. Experimental controls

Reuse the previous successful HPC environment:

- Qwen3.5-4B.
- Existing checkpoint revision.
- NVIDIA L40S where allocated.
- vLLM runtime.
- BF16 precision.
- Temperature 0.
- Seed 42.
- Thinking mode disabled.
- Context length 4096.

Inspect the actual HPC allocation and installed configuration.

Use the same inference settings for E0, E3 and E4 wherever applicable.

For paired comparisons, E0 and E3 should use the same raw model responses, since the inference stage is unchanged.

Run each fresh test prompt three times.

Record differences in runtime, decoding constraints and inference configuration.

Separate cold startup time from warm inference latency.

Do not permanently host the model on HPC.

## 10. Evaluation metrics

Measure the following for each approach and dataset:

### Interpretation

- Capability recognition accuracy.
- Parameter extraction accuracy.
- Raw complete-card accuracy.
- Structured-output validity.
- Correct clarification rate.
- Correct unsupported-request classification.

### Grounding

- Grounding coverage on independently labelled valid cards.
- Correctly accepted grounded cards.
- Incorrectly rejected valid cards.
- Invented parameters.
- Incorrect acceptance of missing or conflicting parameters.
- Grounding failure categories.

### Execution

- End-to-end accuracy.
- Scientific-result correctness.
- Workflow correctness.
- Execution placement correctness.
- False acceptance before dispatch.
- Incorrect ETN or ACP dispatch attempts.
- Repeatability.

### Efficiency

- Median and p95 inference latency.
- Grounding latency.
- Workflow execution latency.
- Total processing latency.
- Input and output token counts.

Report both counts and percentages with explicit denominators.

Report interpretation accuracy separately from conditional scientific-execution accuracy.

If no executions occur, report the conditional accuracy as not measurable rather than 0% or 100%.

Report results at both distinct-case and repeated-attempt levels.

The gold labels must never influence application acceptance or execution decisions.

## 11. Result storage

Create a new experiment directory under the existing root results folder.

Use experiment ID `EXP_002.01`.

Do not overwrite or modify previous EXP-001 and EXP-002 results.

Required structure:

```text
results/
├── README.md
├── experiment_index.csv
├── EXP-001_scenario_interpretation_baseline/
├── EXP-002_interpretation_optimization/
└── EXP_002.01_grounded_interpretation/
    ├── README.md
    ├── protocol.md
    ├── datasets/
    │   ├── dataset_manifest.json
    │   └── heldout_v2.jsonl
    ├── prompts/
    │   ├── E0/
    │   ├── E3/
    │   └── E4/
    ├── schemas/
    ├── preflight/
    │   ├── test_results.txt
    │   ├── grounding_replay.json
    │   ├── smoke_test.jsonl
    │   └── summary.md
    └── runs/
        └── YYYYMMDD_HHMMSS_jobID/
            ├── manifest.json
            ├── E0/
            ├── E3/
            ├── E4/
            ├── references/
            ├── comparison/
            │   ├── comparison.csv
            │   ├── comparison.json
            │   ├── failure_analysis.md
            │   └── report.md
            └── logs/
                ├── slurm.out
                ├── slurm.err
                ├── environment.txt
                └── scoring.log
```

Each approach directory must contain:

- raw_outputs.jsonl
- evaluated_attempts.jsonl
- grounding_results.jsonl, where applicable
- execution_traces.jsonl
- metrics.json
- metrics.csv
- failures.jsonl

When E3 reuses E0 inference outputs, record the exact source artifact, run ID and file hash instead of implying that separate inference was performed.

Each run must have a unique directory.

Record the following in the manifest:

- Generation code commit.
- Scoring code commit.
- Branch and working-tree status.
- Model revision and configuration.
- Prompt hashes.
- Generation schema hashes.
- Grounding implementation version.
- Dataset and reference hashes.
- Dependency versions.
- Slurm job information.
- Expected and recorded attempt counts.
- Artifact hashes.
- Exit status and warnings.

Do not silently modify scoring code after generation. If a scoring defect is discovered, preserve the original evaluation and create a separately versioned rescoring record.

Update the existing experiment index and results README.

Keep large artifacts subject to HPC and repository storage policies.

## 12. Proposed acceptance criteria

The experimental improvements should satisfy:

- Existing deterministic workflows continue to pass.
- No incorrectly accepted missing or ambiguous parameters reach the dispatch boundary in the tested cases.
- No invented parameter reaches scientific execution.
- No unauthorized dispatch occurs in the tested cases.
- E3 preserves the correctly interpreted E0 cards wherever their parameters can be independently grounded.
- E4 produces schema-conforming outputs and does not materially degrade valid-scenario interpretation.
- All authorized scientific executions match their independent reference outputs.
- Grounding coverage improves compared with the previous 27/30 held-out reference cards.
- End-to-end accuracy improves over the E0 baseline on the fresh held-out dataset.

The longer-term target remains at least 90% valid-scenario accuracy. Do not artificially relax the grounding gate or change the dataset to achieve it.

Zero observed failures in this bounded experiment does not establish comprehensive safety.

If E3 or E4 fails, report the actual result and explain the failure.

## 13. Final report

Produce a concise scientific comparison answering:

1. Does deterministic grounding eliminate the observed invented-parameter failures?
2. How many correctly interpreted requests are lost because of grounding limitations?
3. Does constrained generation improve structural reliability?
4. Does constrained generation improve semantic accuracy, or merely output format?
5. Does E4 provide sufficient benefit over E3?
6. Which remaining failures are caused by Qwen, grounding, validation or execution?
7. Are we ready to investigate Approach B?

Update the existing progress documentation and README.

Keep all previous experimental evidence intact.

Do not begin Approach B, introduce another model, fine-tune Qwen or build a multi-agent framework.

Do not automatically push, merge or deploy changes.

Start with repository inspection and CPU-only replay of EXP-002. Proceed to the HPC smoke test only after deterministic grounding tests pass. Freeze the final experimental configuration before running the held-out comparison.