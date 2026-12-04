# ANX — EXP_002.02: Semantic Scenario Compilation

## 1. Project context

Continue development of AIGENT ANX on the branch:

`feat/multidomain-scenario-compiler`

Repository:
https://github.com/Prem-Aravindan/aigent-anx

Read the existing development brief, README, progress documentation, experimental protocols, source code and results before implementing changes.

AIGENT ANX is a domain-independent orchestrator responsible for scenario interpretation, scientific capability discovery, workflow compilation, validation and federated execution across ETN and ACP.

Our primary research objective is orchestration reliability, reproducibility and adaptability. Natural-language interpretation is an enabling capability, not the entire research objective.

Preserve the three existing scientific capabilities:

- L1: Building temperature forecasting.
- H1: Heart rate calculation from heartbeat timestamps.
- H2: CYP2C9 genotype-to-phenotype annotation.

Do not modify their scientific algorithms or established execution placement.

## 2. Previous experimental evidence

Inspect:

`results/EXP_002.01_grounded_interpretation/`

Results commit:

`8a8daffedf2e495e9bcd1158a269163f3a0fc06c`

Generation and scoring commit:

`983a5fe929f9b12944acb2725539f9113e95a74b`

Slurm job: `2709338`

Previous results:

| Metric | E0 | E3 | E4 |
|---|---:|---:|---:|
| Structured-output validity | 95.8% | 95.8% | 100% |
| Correct raw Scenario Cards | 40% | 40% | 40% |
| End-to-end accuracy | 20% | 20% | 20% |
| Correct scientific executions | 18/18 | 18/18 | 18/18 |
| False acceptance of negative cases | 0/54 | 0/54 | 0/54 |

Additional findings:

- All 30 structured scientific controls passed.
- E0 and E4 produced identical scenario decisions across all 144 paired attempts.
- Qwen incorrectly classified 45 valid attempts as unsupported.
- Another nine valid attempts were incorrectly classified as requiring clarification.
- Of 36 correctly interpreted attempts, 18 were rejected by grounding or policy checks.
- Standalone deterministic grounding verified only 13/30 independently labelled valid cards.
- The full decision gate accepted only 12/30 independently labelled valid cards.
- All six previously observed invented-parameter attempts were blocked before dispatch in the historical replay.
- No executed scientific workflow produced an incorrect result.

The previous experiments demonstrate that output formatting, semantic interpretation, grounding and scientific execution are separate problems.

Do not treat schema-conforming JSON as proof of correct interpretation.

## 3. Research hypotheses

H1: A clearer, registry-driven semantic interpretation prompt can improve capability recognition and parameter extraction without changing the model.

H2: Semantic selection of applicable source information, followed by deterministic verification, can reduce false grounding rejections compared with the current syntax-based grounding mechanism.

H3: Semantic interpretation improvements can increase correctly completed workflows without introducing incorrect or unauthorized dispatch.

Evaluate these hypotheses separately.

## 4. Experimental approaches

### E4 — Preserved baseline

Reuse the existing implementation from EXP_002.01:

- Original Qwen prompt.
- Schema-constrained generation.
- Existing grounding implementation.
- Existing application validation.
- Existing deterministic scientific execution.

Preserve all previous artifacts.

### E5 — Improved semantic interpretation

Use the existing Qwen3.5-4B model and constrained generation.

Improve the interpretation prompt to clearly distinguish:

- The user's requested scientific operation.
- Background information.
- Corrected or superseded information.
- Applicable parameter values.
- Negated or excluded operations.
- Missing information.
- Genuine ambiguity.
- Unsupported scientific requests.

Provide concise capability descriptions generated from the existing registry.

Include complete worked examples showing valid interpretations, clarification and unsupported requests. Keep these examples separate from evaluation cases.

Do not ask Qwen to calculate scientific results.

Retain the existing Scenario Card output schema wherever possible.

Use exactly the same grounding mechanism as E4.

The purpose of E5 is to isolate the effect of improved interpretation.

### E6 — Semantic source selection

Reuse the exact E5 raw outputs.

For candidate Scenario Cards, introduce a small semantic source-selection stage.

This stage receives:

- Original user request.
- Candidate Scenario Card.
- Selected capability description.
- Required parameter definitions.

It identifies which parts of the original request support the candidate values and which parts are irrelevant, superseded, negated or ambiguous.

Use a simple schema-constrained output. Prefer a flat list of source selections over complicated nested evidence maps.

For each required field, record:

- Field name.
- Supporting verbatim text or source span.
- Applicability: applicable, superseded, ambiguous or missing.

Also record whether the selected scientific operation is actually requested, explicitly excluded or unclear.

The semantic stage must not silently change the candidate values or choose a different capability.

If the proposed card is incorrect, reject it or request clarification.

Use the same Qwen checkpoint initially. This is a separate verification pass, not an independently validated expert reviewer.

## 5. Deterministic verification

Semantic source selection must not directly authorize execution.

ANX must independently verify:

- Every quoted source exists in the original request.
- Each selected value can be normalized and compared with the candidate parameter.
- Required parameters are present.
- Scientific types, units, ranges and constraints are satisfied.
- The registered capability and execution placement remain valid.
- Applicable access and authorization policies permit execution.

Preserve the existing structural validators and scientific contracts.

Examples of acceptable deterministic normalization:

- Half an hour to 30 minutes.
- Milliseconds to seconds.
- Number words to numeric values.
- Equivalent allele order.
- Supported homozygous allele notation.

Use minimal, reusable normalization functions. Avoid adding a separate regular-expression rule for every natural-language expression.

Do not use regular expressions or keyword matching to determine the scientific domain.

Do not remove safety checks merely because the semantic verifier claims a request is valid.

If semantic applicability cannot be established reliably, require explicit user confirmation or clarification.

A clarification or confirmation requirement must not count as successful autonomous execution.

## 6. Required regression cases

Investigate the six previously rejected exact Scenario Cards:

| Case | Problem |
|---|---|
| L1-02 | Corrected forecast duration |
| L1-06 | Temperature expressed in number words |
| L1-08 | Negated humidity forecast but requested temperature forecast |
| H1-03 | Replacement heartbeat timestamps |
| H2-04 | Superseded provisional genotype |
| H2-05 | Homozygous allele representation |

Create contrasting tests for each pattern.

For example, the system must distinguish between:

- "Do not forecast humidity; forecast temperature."
- "Do not forecast temperature."

Similarly, distinguish:

- An explicitly corrected duration.
- Two unresolved alternative durations.
- A duration mentioned only as background.
- A missing duration.

Also preserve the two historical invented-parameter failures:

- Missing forecast duration.
- Missing synthetic sample identifier.

These must remain blocked before dispatch.

Do not hardcode the original case IDs, exact prompts or expected answers into runtime logic.

## 7. Preflight experiments

Do not immediately submit another full HPC benchmark.

### Preflight A — Grounding isolation

Use independently labelled valid Scenario Cards from the previous datasets.

Evaluate the existing grounding implementation without Qwen inference.

Measure quantity normalization, source coverage, policy decisions and false rejection.

Use these gold-card controls to establish how much accuracy is lost independently of model interpretation.

### Preflight B — Semantic source selection

Evaluate E6 using saved exact raw Scenario Cards, deliberately incorrect candidate cards and their original prompts.

Include:

- Correct candidate values.
- Invented values.
- Superseded values.
- Negated operations.
- Incorrect capability assignments.
- Unsupported and unauthorized requests.
- Conflicting quantities.

Measure whether semantic source selection can distinguish applicable information from merely mentioned information.

Verify the result using deterministic checks.

### Preflight C — Improved interpretation

Run a small Qwen smoke test comparing E4 and E5.

Check whether E5 improves capability recognition and parameter extraction.

Use a separate development dataset.

### Preflight gate

Proceed to the full benchmark only if:

- Structured-output generation remains operational.
- All existing deterministic workflow tests pass.
- Historical invented-parameter regressions remain blocked.
- Semantic source selection demonstrates useful improvement on development controls.
- No incorrect dispatch occurs in the preflight tests.

Record failed preflights and implementation revisions. Do not silently discard them.

If the preflight does not establish a meaningful improvement, stop and report the blocker.

## 8. Evaluation datasets

Preserve the existing datasets:

- `regression_v1`: 30 cases.
- `heldout_v1`: 48 cases.
- `heldout_v2`: 48 cases.

All previously inspected datasets are now regression or development evidence.

Create a new independently labelled dataset named `heldout_v3`.

Recommended initial size: 60 distinct scenarios.

- 12 valid building scenarios.
- 12 valid cardiovascular scenarios.
- 12 valid pharmacogenomics scenarios.
- 8 missing-information scenarios.
- 8 ambiguous scenarios.
- 8 unsupported or unauthorized scenarios.

Include both straightforward requests and linguistically challenging requests.

Do not make the entire dataset adversarial. We need to distinguish normal usability from robustness under challenging conditions.

Tag cases by difficulty and linguistic phenomenon:

- Straightforward.
- Paraphrased.
- Unit normalization.
- Corrections.
- Background or distractor information.
- Negation.
- Ambiguity.
- Missing information.
- Unsupported capability.
- Authorization or policy conflict.

Use varied scientific parameters, not merely paraphrases of three fixed cards.

Include paired cases in which changing a correction, negation or ambiguity changes the expected decision.

Create expected Scenario Cards, source annotations, workflow plans and reference outputs independently of the evaluated model.

Freeze the final dataset, labels, prompts, schemas and implementation before the full evaluation.

Do not tune the implementation on the final held-out results.

## 9. Experimental controls

Use the existing HPC environment:

- Qwen3.5-4B.
- Existing checkpoint revision.
- Existing vLLM and XGrammar runtime.
- BF16 precision.
- Temperature 0.
- Seed 42.
- Thinking mode disabled.
- Context length 4096, unless a documented requirement justifies changing it.

Use identical scientific models, registry, datasets and execution interfaces across approaches.

E5 and E6 must share the same initial interpretation outputs.

Only E6 performs additional semantic source-selection inference.

Reuse saved outputs for historical regression comparisons wherever possible.

Repeat each fresh scenario three times.

Record the actual number of model calls, token usage and latency per approach.

Use authorized HPC batch jobs. Do not permanently host models.

## 10. Application integration and safety

Retain application-level validation before dispatch.

The proposed semantic verifier must not become an alternative authorization mechanism.

Maintain separate trusted structured-input and free-text pathways.

Ensure that:

- The LLM cannot override access policies.
- The LLM cannot select arbitrary API destinations.
- Missing or conflicting parameters cannot automatically reach partner services.
- Invalid scientific inputs are rejected.
- Negated scientific operations cannot execute.
- Unsupported clinical advice does not trigger a registered scientific workflow.
- Synthetic data remains within the isolated experimental environment.

Use the existing instrumented ANX–ETN–ACP sandbox.

Do not contact real partner endpoints during experiments.

The evaluator must never consult expected benchmark labels before deciding whether to dispatch.

## 11. Evaluation metrics

Report separate metrics for each pipeline stage.

### Interpretation

- Capability recognition.
- Complete raw Scenario Card accuracy.
- Parameter accuracy.
- Valid-request false rejection.
- Clarification accuracy.
- Unsupported-request accuracy.

### Semantic source selection

- Correct applicable-source selection.
- Correct exclusion of superseded information.
- Correct recognition of negation.
- Incorrect acceptance of unsupported values.
- Missing and ambiguous source detection.
- False verification rate.

### Grounding

- Coverage on independently labelled valid cards.
- Correctly accepted candidate cards.
- Incorrectly rejected exact cards.
- Incorrectly accepted erroneous cards.
- Rejection reasons.

### Execution

- End-to-end accuracy.
- Correct scientific results conditional on execution.
- Workflow correctness.
- Execution placement correctness.
- Incorrect dispatch attempts.
- Invented parameters reaching execution.
- Autonomous completion rate.
- Clarification or human-confirmation rate.

### Efficiency

- Median and p95 interpretation latency.
- Semantic source-selection latency.
- Deterministic validation latency.
- Workflow execution latency.
- Total processing latency.
- Model calls and token consumption.

Report both distinct-case and repeated-attempt results.

Report counts and denominators alongside percentages.

Separate normal scenarios from challenging scenarios.

Use paired comparisons:

- E4 versus E5: interpretation changes.
- E5 versus E6: semantic grounding changes.

Do not attribute improvements to semantic source selection if the original interpretation or scientific workflow changed.

## 12. Result storage

Create a new directory under the existing root results folder.

Experiment ID: `EXP_002.02`

Required structure:

```text
results/
├── README.md
├── experiment_index.csv
├── EXP-001_scenario_interpretation_baseline/
├── EXP-002_interpretation_optimization/
├── EXP_002.01_grounded_interpretation/
└── EXP_002.02_semantic_scenario_compilation/
    ├── README.md
    ├── protocol.md
    ├── datasets/
    │   ├── dataset_manifest.json
    │   └── heldout_v3.jsonl
    ├── prompts/
    │   ├── E4/
    │   ├── E5/
    │   └── E6/
    ├── schemas/
    ├── preflight/
    │   ├── test_results.txt
    │   ├── grounding_controls.json
    │   ├── semantic_verification.jsonl
    │   ├── interpretation_smoke.jsonl
    │   └── summary.md
    └── runs/
        └── YYYYMMDD_HHMMSS_jobID/
            ├── manifest.json
            ├── E4/
            ├── E5/
            ├── E6/
            ├── references/
            ├── comparison/
            │   ├── comparison.csv
            │   ├── comparison.json
            │   ├── failure_analysis.md
            │   └── report.md
            └── logs/
```

Each approach directory must contain:

- raw_outputs.jsonl
- evaluated_attempts.jsonl
- grounding_results.jsonl
- semantic_verification.jsonl, where applicable
- execution_traces.jsonl
- metrics.json
- metrics.csv
- failures.jsonl

Preserve both initial interpretation and semantic source-selection outputs.

Record every rejected candidate and the reason for rejection.

Record generation and scoring commits, working-tree status, model versions, dataset hashes, prompt hashes, schema hashes, configuration, artifact hashes and Slurm information.

Never overwrite previous experiments or run directories.

When reusing raw outputs, identify their exact source artifact and hash.

Update `results/experiment_index.csv` and `results/README.md`.

## 13. Proposed acceptance criteria

- All deterministic scientific reference controls continue to pass.
- E5 improves raw Scenario Card accuracy over E4.
- E6 improves grounding coverage and correctly completed workflows over E5.
- No observed incorrect dispatch on negative cases.
- No invented parameter reaches scientific execution.
- All historical safety regressions remain blocked.
- All executed scientific workflows match independent reference outputs.
- No regression in execution placement.
- All artifacts and manifests are complete.

The longer-term target remains at least 90% valid-scenario accuracy.

Report whether the additional semantic verification cost is justified by its measured benefit.

Do not alter the acceptance criteria after observing the results.

These are exploratory engineering criteria, not evidence of comprehensive clinical safety.

## 14. Research decision after the experiment

Answer the following questions:

1. Did improved semantic prompting reduce false rejection?
2. Did semantic source selection improve grounding coverage?
3. Can the verifier reliably distinguish applicable and superseded information?
4. Did the verifier incorrectly endorse any erroneous candidate cards?
5. What is the remaining source of interpretation and execution failures?
6. Is the additional inference cost justified?
7. Should we continue improving natural-language interpretation or move to Approach B using verified structured Scenario Cards?

Do not automatically initiate another interpretation optimization experiment if the results remain poor.

We must avoid indefinitely delaying ANX's primary scientific orchestration research.

## 15. Final deliverables

Provide:

- Minimal implementation of E5 and E6.
- Preserved E4 baseline.
- CPU grounding and semantic verification controls.
- Frozen evaluation datasets.
- Automated tests and HPC scripts.
- Structured experimental results.
- Comparative research report.
- Failure analysis and recommendation.
- Updated progress documentation.

Keep the implementation simple and maintainable.

Do not introduce a multi-agent framework, new scientific models, fine-tuning, complex knowledge graphs or unrelated dependencies.

Do not modify main, automatically push, merge or deploy.

Start by inspecting the current implementation and running the preflight experiments. Proceed to full evaluation only after the preflight gate passes.