# ANX Stage 2 — Experiment 02: Scenario Interpretation Optimization

## 1. Context

Continue development of AIGENT ANX on the existing experimental branch.

Read the existing README, development brief, progress documentation, implementation and evaluation scripts before making changes.

AIGENT ANX is responsible for scenario interpretation, model selection, workflow compilation and federated orchestration across ETN and ACP.

Our research objective is to establish a reliable, reproducible, domain-independent orchestration architecture. We are not developing new scientific models.

The current implementation supports three scientific capabilities:

- L1: Building temperature forecasting.
- H1: Heart rate calculation from heartbeat timestamps.
- H2: CYP2C9 genotype-to-phenotype annotation.

The deterministic execution pipeline must remain unchanged unless an actual implementation defect is identified.

## 2. Previous experimental results

Experiment 01 used Qwen3.5-4B through vLLM on the HPC environment.

Results:

| Metric | Baseline |
|---|---:|
| Structured reference workflows | 3/3 |
| Valid free-text scenarios | 39/54 (72.2%) |
| H1 accuracy | 18/18 (100%) |
| H2 accuracy | 12/18 (66.7%) |
| L1 accuracy | 9/18 (50%) |
| Missing-information handling | 6/12 (50%) |
| Ambiguity handling | 12/12 (100%) |
| Unsupported-request handling | 12/12 (100%) |
| Overall status accuracy | 69/90 (76.7%) |
| Raw output repeatability | 30/30 distinct cases |

The experiment contained 30 distinct prompts with three repetitions each.

The main problems were:

- Valid temperature forecasting requests incorrectly classified as unsupported.
- Valid pharmacogenomic requests incorrectly classified as unsupported.
- Missing parameters incorrectly treated as unsupported requests.
- A missing forecast horizon was replaced with an invented value of 15 minutes.
- Structural validation accepted a semantically ungrounded Scenario Card.

All 39 executed free-text workflows produced the expected scientific results.

However, investigate whether the evaluation harness only executes scenarios whose expected test label is ready. This could conceal incorrect ready decisions during actual usage.

## 3. Research objective

Investigate whether improved prompting or decomposed scenario interpretation can improve accuracy without modifying the underlying scientific models or deterministic orchestration layer.

Research questions:

- Does separating capability recognition from parameter extraction improve interpretation?
- Can semantic grounding prevent invented parameters?
- Does the additional inference overhead justify the accuracy improvement?
- Can we improve generalization across different scenario phrasings and scientific inputs?

## 4. Experimental approaches

Implement and compare three approaches.

### E0 — Original baseline

Preserve the original single-pass interpreter using prompt version `stage2-card-v1`.

Do not overwrite its implementation, configuration or existing results.

### E1 — Improved single-pass interpretation

Use Qwen3.5-4B to produce a complete Scenario Card in a single inference call.

Improve the prompt using:

- Clear capability descriptions generated from the registry.
- Explicit distinction between supported intent and missing parameters.
- Clear instructions regarding ambiguity and unsupported requests.
- Diverse examples of natural-language scenario descriptions.
- Explicit prohibition against inventing parameters.
- Structured output requirements.

Every extracted parameter must have evidence in the user input or an explicitly authorized default.

### E2 — Two-stage interpretation

Stage 1: Capability recognition.

Identify the requested scientific capability using the registry descriptions.

Stage 2: Parameter extraction.

Provide the selected capability's schema to Qwen and extract only the relevant parameters.

Determine whether the scenario is ready, requires clarification or is unsupported.

Use the same deterministic semantic and structural validation layer as E1.

Do not introduce a multi-agent framework. Two sequential inference calls are sufficient.

## 5. Semantic grounding

Implement a minimal grounding mechanism.

For each extracted parameter, record:

- Parameter name.
- Extracted value.
- Supporting text from the original user request.
- Whether the value was explicitly provided, deterministically normalized or supplied through an authorized default.

Verify that the supporting text exists in the original input and supports the extracted value.

For example, "one hour" may be normalized to 60 minutes.

If the forecast duration is missing, the model must not infer 15 or 60 minutes.

Missing parameters must remain missing until clarified or an authorized default is explicitly confirmed.

Return one of:

- `ready`
- `needs_clarification`
- `unsupported`

For clarification responses, identify the missing or ambiguous fields and provide a concise clarification question.

Do not use hardcoded keyword matching, regular expressions or substring matching to determine the scientific scenario. Deterministic parsing and normalization of already identified quantities are acceptable.

The model must not control API destinations, permissions, executable code or execution placement.

## 6. Evaluation dataset

Preserve the original 30-case benchmark as a regression suite.

Create a new, separately versioned held-out benchmark with at least 48 distinct cases:

- 10 valid building scenarios.
- 10 valid cardiovascular scenarios.
- 10 valid pharmacogenomics scenarios.
- 6 missing-information scenarios.
- 6 ambiguous scenarios.
- 6 unsupported or unauthorized scenarios.

Introduce actual scientific parameter variation rather than only paraphrasing the original inputs.

Building scenarios:

- Different supported forecast horizons.
- Different temperature thresholds.
- Different ways of expressing time and temperature.

Cardiovascular scenarios:

- Different heartbeat intervals.
- Different timestamp sequences.
- Different supported representations of time units.
- Invalid, duplicated or unordered timestamps.

Pharmacogenomics scenarios:

- Different supported CYP2C9 diplotypes.
- Reversed allele order where scientifically equivalent.
- Unknown alleles.
- Missing genotype information.

Verify the scientific reference mappings before creating expected labels.

Generate independent expected Scenario Cards, execution plans and numerical or categorical reference outputs.

Keep development examples separate from held-out cases. Freeze the held-out dataset and its expected outputs before running the final comparison.

Do not tune prompts using held-out results.

## 7. Experimental controls

Use the same model checkpoint, GPU environment, inference precision and decoding settings for all approaches wherever possible.

Reuse the previous successful configuration:

- Qwen3.5-4B.
- vLLM.
- BF16.
- Temperature: 0.
- Seed: 42.
- Thinking mode disabled.
- Context length: 4096.

Inspect the previous run configuration and reproduce it rather than assuming environment paths.

Run E0, E1 and E2 against the same datasets.

Repeat every test case three times.

Record any configuration differences, retries, model failures, truncated responses and missing results.

Do not replace the model, fine-tune it or change scientific execution algorithms during this experiment.

## 8. Evaluation metrics

Calculate metrics independently for each approach and scientific domain:

- Domain selection accuracy.
- Capability selection accuracy.
- Parameter extraction accuracy.
- Complete Scenario Card accuracy.
- Status classification accuracy.
- Correct clarification rate.
- False rejection rate for valid requests.
- False acceptance rate for invalid requests.
- Invented parameter rate.
- Workflow correctness.
- Scientific result correctness.
- Execution placement correctness.
- End-to-end accuracy.
- Repeatability.
- Inference latency.
- Workflow execution latency.
- Total processing latency.
- Input and output token consumption.

Include counts and denominators alongside percentages.

Report raw model performance separately from performance after deterministic validation.

Measure both individual attempts and distinct test cases. Do not treat three identical repetitions as three independent scientific examples.

For latency, report median and p95, separating model startup from warm inference.

## 9. Evaluation integrity and safety

The expected benchmark label must never influence the runtime decision to accept or reject a scenario.

Evaluate every generated card through the actual application validation and authorization pipeline.

For unsuitable requests, use a controlled execution sandbox or instrumented service mocks to verify whether a job would have been dispatched incorrectly.

Record false acceptance even when the benchmark prevents actual execution for safety.

Ensure that:

- Missing parameters do not trigger execution.
- Ambiguous requests do not trigger execution.
- Unauthorized requests do not trigger execution.
- Invented parameters are detected and rejected.
- ETN-local tasks do not trigger ACP jobs.
- Temperature forecasting preserves the existing ACP execution path.

Add regression tests for all seven previously identified failing cases.

## 10. Result storage — mandatory

Create a permanent `results/` directory in the main repository root.

Organize experiments using the following structure:

```text
aigent-anx/
└── results/
    ├── README.md
    ├── experiment_index.csv
    │
    ├── EXP-001_scenario_interpretation_baseline/
    │   ├── manifest.json
    │   ├── summary.md
    │   ├── raw/
    │   ├── metrics/
    │   └── logs/
    │
    └── EXP-002_interpretation_optimization/
        ├── README.md
        ├── protocol.md
        ├── datasets/
        │   ├── regression_v1.jsonl
        │   └── heldout_v1.jsonl
        ├── prompts/
        │   ├── E0_original/
        │   ├── E1_single_pass/
        │   └── E2_two_stage/
        └── runs/
            └── YYYYMMDD_HHMMSS_jobID/
                ├── manifest.json
                ├── E0/
                │   ├── raw_outputs.jsonl
                │   ├── evaluated_attempts.jsonl
                │   ├── metrics.json
                │   ├── metrics.csv
                │   └── failures.jsonl
                ├── E1/
                │   └── ...
                ├── E2/
                │   └── ...
                ├── references/
                ├── comparison/
                │   ├── comparison.csv
                │   ├── comparison.json
                │   └── report.md
                └── logs/
                    ├── slurm.out
                    ├── slurm.err
                    └── environment.txt
```

If previous experiment outputs exist, preserve them unchanged and organize copies under EXP-001 with their provenance. Do not fabricate missing historical artifacts.

Every new execution must create a unique run directory.

Never overwrite previous experimental results.

The manifest must record:

- Experiment and run IDs.
- Git commit and branch.
- Model checkpoint and revision.
- Prompt versions and hashes.
- Dataset versions and hashes.
- Scientific model and registry versions.
- Dependency versions.
- GPU and inference configuration.
- Slurm job ID.
- Start and completion timestamps.
- Random seeds.
- Expected and recorded attempt counts.
- Exit status.
- Known warnings and limitations.

Save all raw outputs, intermediate interpretation stages, validated cards, execution traces and failed attempts.

Update `results/experiment_index.csv` after each run.

Store large artifacts according to repository and HPC storage policies. Do not commit model weights, secrets, sensitive data or unnecessary large logs to GitHub.

## 11. Proposed acceptance criteria

- Existing deterministic reference workflows and tests remain successful.
- Zero false acceptance of missing, ambiguous or unauthorized scenarios in the tested dataset.
- Zero invented parameters in executed Scenario Cards.
- All authorized scientific outputs match independent reference outputs.
- No regression in execution placement.
- Improve held-out valid-scenario accuracy over E0.
- Target at least 90% valid-scenario accuracy.
- Complete provenance and result persistence.

These are proposed exploratory engineering targets, not consortium-approved or clinical acceptance criteria.

If neither E1 nor E2 meets the targets, report the failure rather than changing the evaluation criteria.

## 12. Final deliverables

Provide:

1. Implementation of E0, E1 and E2.
2. Versioned regression and held-out datasets.
3. Automated evaluation scripts.
4. HPC-compatible execution instructions and Slurm script.
5. Structured experiment results under `results/`.
6. Comparative research report.
7. Failure analysis.
8. Recommendation on which approach to retain.
9. Updated README and progress documentation.

Keep implementation minimal and maintainable.

Do not start Approach B, semantic model discovery, dynamic workflow generation or multi-agent orchestration yet.

Do not automatically push, merge or deploy changes.

Begin by inspecting the existing implementation and benchmark artifacts. Fix evaluation integrity issues first, then implement the experimental approaches and execute the comparison within an authorized HPC allocation.