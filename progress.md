# Stage 2 progress

## Baseline

- Inspected commit `621f92ec17faefe3c2d3632aa67ffe450f6dedf6`. ANX receives a temperature-only card, validates 30 days of reference ETN history, submits one ACP job, checks forecast timestamps, and compares the peak with a threshold. ANX and ACP persist runs and jobs in SQLite. Scenario Studio uses the partner-facing v1 routes.
- Ran the baseline suite with Python 3.12.15 and the repository's pinned dependencies. All 3 tests passed. The system Python 3.11 lacked the required packages.
- Created the local `feat/multidomain-scenario-compiler` branch. The development brief was already an untracked workspace file.

## Plan

1. Define strict Scenario Cards and a capability registry. Add experimental ANX and ETN routes, reuse the forecast workflow and SQLite run lifecycle, and verify placement and reference outputs on CPU.
2. Run the existing Qwen checkpoint through a finite Slurm job with a registry-derived prompt and strict output validation. Require explicit Scenario Card submission for execution.
3. Run a separate 30-case benchmark three times. Record raw responses, validation and execution outcomes, per-attempt provenance, and denominators.

## Deterministic workflows

- Added `pilot0/stage2/scenarios.py`, experimental run routes in `pilot0/anx.py`, and two authorized local computation routes in `pilot0/etn.py`. The temperature workflow shares the existing ETN and ACP path. The experimental run store uses a separate SQLite file.
- H1 follows the WFDB mean RR calculation. H2 uses the six diplotypes from CPIC 2020 Table 1, with equivalent reversed allele order accepted. L1 directly reuses the pre-pilot model and fixed synthetic history.
- The first CPU run passed all 5 tests, covering the 3 baseline tests, all 3 reference workflows, repeat submissions and scientific reproducibility, and invalid or unauthorized Scenario Cards.

## HPC inspection

- Located the existing `Qwen/Qwen3.5-4B` checkpoint in `~/cardBot/cardBOT/models/Qwen3.5-4B`. Its lock file identifies revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`. The two safetensors shards total about 8.8 GiB. Model config declares bfloat16 with no quantization config. The local tokenizer and Jinja chat template support disabling thinking.
- The existing `~/cardBot/cardBOT/.venv-serve` runtime contains vLLM 0.34.0, PyTorch 2.14.0+cu132, and Transformers 5.22.2. The login node has no GPU device. Slurm lists L40, A100 and RTX A5000 nodes and accepted a single-L40 allocation dry run under the existing `developers` account.

## Stage 2 benchmark results

Slurm job `2707338` finished with exit code 0 in 2 minutes 44 seconds on an NVIDIA L40S with 46,068 MiB total memory and driver 620.70.10. The checkpoint ran locally in text-only bfloat16 with no quantization. vLLM used a 4,096-token context limit, 384 maximum generated tokens, greedy decoding, seed 42, GPU memory utilization 0.65, and the checkpoint's chat template with thinking disabled. The raw report records the prompt version `stage2-card-v1`, prompt and checkpoint metadata hashes, and the model revision. Engine initialization took 63.23 seconds after the runtime import.

All three independently calculated references matched the structured ANX executions.

| Pilot | Reference result | ACP jobs per run |
| --- | --- | --- |
| L1 | 28.62, 28.71, 28.80, 28.89 °C at successive 15-minute steps. The 28.89 °C peak exceeds 25 °C. | 1 |
| H1 | 75 bpm from the five beat timestamps. The reference computes seconds between beats with NumPy and applies the WFDB mean RR calculation. | 0 |
| H2 | CYP2C9 `*1/*3` has score 1.0 and intermediate metabolizer phenotype. | 0 |

Scientific sources are the [WFDB processing reference](https://wfdb.readthedocs.io/en/latest/processing.html) and [CPIC CYP2C9 NSAID guideline, Table 1](https://files.cpicpgx.org/data/guideline/publication/NSAID/2020/32189324.pdf#page=2). The L1 forecast reference came from calling the existing model directly on the fixed synthetic dataset.

| Measure | Observed |
| --- | --- |
| Recorded Qwen interpretations and retries | 90 of 90, zero retries |
| Validated interpretation envelopes | 90 of 90 |
| Raw and validated decision accuracy | 69 of 90 each |
| Raw domain, scenario, all parameters and full card accuracy on complete requests | 39 of 54 each |
| Raw parameter fields correct on complete requests | 117 of 162 |
| Validated full-card and end-to-end accuracy on complete requests | 39 of 54 each |
| Correct workflow, placement and scientific result among executed Qwen proposals | 39 of 39 each |
| Correct clarification on missing information | 6 of 12 |
| Correct clarification on ambiguity | 12 of 12 |
| Correct unsupported decisions | 12 of 12 |
| Identical raw and validated outputs across three repetitions | 30 of 30 cases |
| Correct scientific result on all three repetitions | 13 of 18 complete cases |
| Interpretation latency across 90 requests, excluding model startup | 0.181 s median, 1.068 s maximum |
| ANX execution and polling latency across 39 Qwen proposals | 0.133 s median, 0.558 s maximum |

Qwen marked three L1 and two H2 paraphrases unsupported in every repetition, accounting for 15 false rejections. For the two misclassified incomplete prompts, it rejected one and guessed a 15-minute horizon for the other. The benchmark recorded the three resulting false-ready decisions and withheld them from execution. The isolated ACP database had 10 jobs for 10 unique L1 run IDs, covering the structured reference and nine Qwen proposals. No execution was attempted for the 15 rejected complete requests.

The single-checkpoint, single-GPU greedy benchmark measures repeatability within one offline job. The 30 prompts are a small fixed sample. Schema validation checks allowed fields and values, while free-text intent can still be misread or missing details can be guessed. The local interpreter returns a proposal for review before any explicit run submission. A future benchmark can use new held-out prompts to assess whether prompt changes improve clarification and reduce false rejections.

Use the README commands to reproduce the experiment. This workspace retains the [raw output](.pilot0/stage2/raw-2707338.jsonl), [scored report](.pilot0/stage2/report-2707338.json), and [Slurm log](.pilot0/stage2/qwen-2707338.log) under the ignored `.pilot0/stage2` directory. The report includes all gold cards, independent references, raw generations, validation outcomes, execution traces, and timing samples.

## Final CPU verification

Ran `python -m unittest discover -s tests -v` in the Python 3.12.15 environment with the repository pins. All 13 tests passed, including the three legacy tests. The experimental cases exercise independent scientific references, duplicate submissions, scope and units, malformed model output, authorization, unavailable ETN and ACP, an invalid ETN reply, and failed or timed-out ACP jobs. Fixed three validation issues found during testing. The experimental API rejects non-finite JSON numbers with HTTP 422. ANX rejects a boolean CYP2C9 activity score and a heart-rate result inconsistent with the submitted timestamps.

The final replay reproduced all 90 interpretation scores and the independent reference outputs. The isolated ACP database again contained exactly 10 jobs for 10 run IDs. ANX also passed a startup isolation test that makes the experimental database unavailable and verifies that the legacy run API still responds.

## Experiment 02 interpretation optimization

Froze the original 30-case regression set and a separate 48-case held-out set with varied forecast horizons, thresholds, timestamp sequences and CYP2C9 diplotypes. Ran E0, E1 and E2 three times per case with the existing local Qwen3.5-4B checkpoint. Slurm job 2707756 and the isolated CPU scoring pass completed successfully. All 702 attempts were recorded. All 48 independent structured controls and all 27 CPU tests passed. The ANX, ETN, ACP and scientific algorithms retain the Experiment 01 implementation.

The new scorer sent every parseable candidate through authenticated ANX with instrumented downstream calls. E0 reproduced all 90 original regression outputs, achieved 57/90 complete held-out cards, and completed 51/90 held-out attempts end to end. E1 and E2 both achieved 0/90 complete cards after validation and 0/54 false accepts on negative held-out attempts. Evidence format failures were the principal barrier to execution. E0 sent one incomplete temperature case to shadow ACP and one incomplete pharmacogenomics case to shadow ETN, each in all three repetitions. The grounding safeguard blocked those from scientific execution.

Retain E0 as the research baseline with explicit card review. The evidence-constrained single-pass and decomposed arms did not meet the accuracy target. The full report records raw and validated performance, failure provenance, reference controls and timing. [Experiment 02 report](results/EXP-002_interpretation_optimization/runs/20261203_165239_2707756/comparison/report.md) · [Experiment index](results/experiment_index.csv)

## EXP_002.01 grounded scenario interpretation

Added the opt-in ANX text endpoint, deterministic source checks, and E4 constrained decoding with the original prompt bytes. The structured partner endpoints and registered scientific methods continue to pass integration and reference tests. E0 and E3 use identical model outputs. The free-text API requires separate credentials and evaluates grounding before dispatch.

The CPU replay preserved all 96 previously correct cards from 234 saved attempts and blocked all six previously observed inventions before partner dispatch. All 48 scientific controls matched. Grounding coverage on the previous held-out set improved from 27/30 to 30/30. The E4 development smoke test produced eight schema-conforming responses, grounded all three valid cases and passed no negative case to dispatch. The ambiguous duration was classified as unsupported. All 52 CPU tests passed.

The user ran Slurm job 2709338 on 4 December 2026. The frozen scorer checked all 432 evaluations from 288 model calls. All three arms attained 36/90 exact raw cards and 18/90 correct end-to-end results on the 48 new held-out prompts. E4 improved schema validity from 138/144 to 144/144. Its model statuses and cards agreed with E0 on all 144 pairs. The grounded arms each rejected 15 exact cards for unverifiable quantities and three because the policy guard applied a humidity exclusion to a requested temperature forecast. Quantity grounding coverage improved from 10/30 to 13/30. All 30 structured workflows and all 18 actual executions per arm matched independent science and placement. No incorrect dispatch was observed.

Retain the grounding gate and treat constrained decoding as an output-format control. Interpretation and grounding quality remain the priority within Approach A. [Completed comparison](results/EXP_002.01_grounded_interpretation/runs/20261204_092336_2709338/comparison/report.md) · [Preflight and reproduction](results/EXP_002.01_grounded_interpretation/README.md) · [Experiment index](results/experiment_index.csv)

## EXP_002.02 semantic scenario compilation

Implemented E5 with a registry-driven interpretation prompt and E6 with constrained source selection for the exact E5 card. E4 and E5 continue through the previous application gate. E6 runs through the authenticated text endpoint with independent scope, evidence, parameter and policy checks. ETN, ACP and the registered scientific algorithms are unchanged.

All 70 CPU tests and all 78 historical structured replays passed. The previous gate accepted 12/30 valid gold cards on heldout_v2. With fixed verbatim selections, E6 recovered all six previously rejected exact cards and blocked all ten unsuitable control candidates before dispatch, including both historical inventions. This establishes deterministic feasibility with known source selections. Qwen's semantic source selection still needs GPU validation.

The user ran GPU preflight 2709465 and then held-out job 2709486. The preflight passed all 15 gates. The frozen scorer checked all 540 held-out evaluations from 450 model calls. E5 improved exact raw cards from 48/108 to 84/108 and end-to-end success from 33/108 to 54/108. It used a historical training duration absent from the current request and made three incorrect sandbox dispatches. E6 blocked those dispatches and completed 30/108 valid attempts. Its 90 added calls recovered three correct completions and lost 27.

All 36 structured controls matched their independent reference outputs, workflows and execution placement. Proceed with Approach B using verified structured Scenario Cards. [Held-out comparison](results/EXP_002.02_semantic_scenario_compilation/runs/20261204_105322_2709486/comparison/report.md) · [Preflight and reproduction](results/EXP_002.02_semantic_scenario_compilation/README.md)
