# Experiment 02 comparison

## Findings

Experiment 02 recorded 702 attempts across 78 distinct prompts in Slurm job 2707756 on one NVIDIA L40S. Inference used the original Qwen3.5-4B revision and BF16, temperature 0, seed 42, context length 4096 and thinking disabled. Slurm completed in 9 minutes 1 second. One shared vLLM engine initialized in 65.113 seconds after runtime import. There were zero retries, truncated responses or missing attempts. E0 reproduced all 90 original regression outputs byte for byte.

| Held-out outcome | E0 original | E1 grounded single pass | E2 two stage |
| --- | ---: | ---: | ---: |
| Raw exact card | 57/90 | 45/90 | 15/90 |
| Validated exact card | 57/90 (63.3%) | 0/90 | 0/90 |
| Distinct valid cases with three exact cards | 19/30 | 0/30 | 0/30 |
| End-to-end correct | 51/90 (56.7%) | 0/90 | 0/90 |
| Correct clarification | 27/36 | 33/36 | 33/36 |
| Correct unsupported classification | 12/18 | 9/18 | 9/18 |
| Raw false ready on negative cases | 9/54 | 3/54 | 6/54 |
| False acceptance after validation | 3/54 | 0/54 | 0/54 |
| Negative cases that reached isolated science | 0/54 | 0/54 | 0/54 |
| Warm inference p50 / p95 | 0.179 / 1.129 s | 0.250 / 1.433 s | 0.483 / 1.671 s |

Neither grounded approach beat E0 on the held-out valid scenarios or reached the 90% target. The lack of false acceptance for E1 and E2 accompanied rejection or clarification of every valid request. On regression cases E0 completed 39/54 end to end. E1 and E2 completed 0/54 each. Each approach repeated its exact raw stage text on all 78 distinct cases. Repetitions show consistency within this job, including consistent errors.

### Interpretation failures and the value of decomposition

E1 emitted a single evidence string in 69 of its 75 ready responses across both datasets. The remaining six used a map and omitted required field quotes, such as the room ID or the gene and sample IDs. E2 emitted a single string in all 87 ready responses. These model-output failures occurred even when the underlying card matched the expected scientific inputs. The strict gate rejected them. E2 also emitted the synthetic subject ID as the scenario ID in several extraction responses.

E2's recognition stage selected the correct capability for 72/90 complete held-out attempts and 51/54 complete regression attempts. Correct capability selection often failed to carry through to extraction. E2 used 243 calls for 144 held-out attempts, compared with 144 calls for E1. Median inference latency rose from 0.250 to 0.483 seconds with no increase in validated correct cards. E2 used fewer input tokens on this held-out set, 102,771 versus 135,504, and more output tokens, 6,840 versus 5,007.

The raw-versus-validated score isolates output protocol failures. The arms also differ in prompt, schema and instructions, so these results cannot quantify the effect of decomposition alone.

### Label-blind dispatch audit and scientific controls

E0 accepted two distinct incomplete prompts in all three repetitions. It supplied a 15-minute horizon in regression case missing-02, and a synthetic sample ID in held-out case missing-06. Authenticated ANX submitted the first to the instrumented ACP boundary and sent the second to the instrumented ETN boundary. Both were withheld from scientific execution by the independent grounding safeguard. For E1, a raw false-ready candidate on held-out missing-03 also crossed the shadow boundary. Its malformed evidence prevented method-level acceptance. Gold labels played no role in either dispatch decision.

The gold-card grounding audit could verify 18/18 regression and 27/30 held-out complete requests with no model-provided evidence. The uncovered expressions were “half an hour,” labeled allele slots, and a named allele stated to be on both copies. E0 had six exact held-out cards across two cases that the same replay safeguard withheld because it could not verify those expressions. The invention metric excludes a correct gold value that the parser cannot verify and uses known or deliberately omitted fields to identify unsupported inventions. The per-attempt data record parser coverage gaps separately.

All 48 structured controls matched their independent workflow, placement and scientific references. All 90 E0 scientific replays also matched, including 27 temperature runs with one ACP job each and 63 ETN-local runs with zero ACP jobs. No negative-case candidate ran through the scientific sandbox. No E1 or E2 proposal reached scientific execution, so there is no conditional scientific-result estimate for either approach. Grounding and the isolated transport are safeguards of the replay. Grounded quantities alone cannot establish the safety or intent of a user request.

### Recommendation

Retain E0 as the comparison baseline and for uses that require a person to review and submit the card. Neither E1 nor E2 is ready to replace it. Preserve the label-blind dispatch audit and reference controls. If interpretation optimization continues, test a single-pass, schema-constrained evidence map with fully worked valid examples and broader deterministic normalization on newly frozen cases. E2's recognition score motivates a separate test of capability selection, while its measured extraction quality and latency do not justify retaining the current two-stage pipeline.

[Run manifest](../manifest.json) · [Combined CSV](comparison.csv) · [Structured controls](../references/structured_replay.json)

## Detailed metrics

Accuracy counts use eligible attempts. A distinct case passes when every eligible repetition passes and the expected repetitions are recorded. An error counts against a distinct case if it occurs in any repetition.

Repeatability compares exact raw stage text or the validated status, card and clarification. The first repetition is the reference for attempt-level repeatability. A missing reference output or incomplete case fails case-level repeatability. Repeatability requires at least two scheduled repetitions.

Latency percentiles use recorded timings in seconds. Warm inference and workflow execution have separate denominators. Consult the comparison CSV for domain and group breakdowns and the approach failure logs for individual attempts.


## heldout_v1

- E0 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.
- E1 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.
- E2 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.

### Attempt metrics

| Metric | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 3/54 (5.6%) | 0/54 (0.0%) | 0/54 (0.0%) |
| end_to_end_accuracy | 51/90 (56.7%) | 0/90 (0.0%) | 0/90 (0.0%) |
| executed_invented_parameter | 0/51 (0.0%) | — | — |
| execution_placement_correctness | 51/90 (56.7%) | 0/90 (0.0%) | 0/90 (0.0%) |
| false_execution | 0/54 (0.0%) | 0/54 (0.0%) | 0/54 (0.0%) |
| raw_capability_selection | 57/90 (63.3%) | 45/90 (50.0%) | 39/90 (43.3%) |
| raw_complete_card | 57/90 (63.3%) | 45/90 (50.0%) | 15/90 (16.7%) |
| raw_correct_clarification | 27/36 (75.0%) | 33/36 (91.7%) | 33/36 (91.7%) |
| raw_domain_selection | 57/90 (63.3%) | 45/90 (50.0%) | 39/90 (43.3%) |
| raw_false_accept | 9/54 (16.7%) | 3/54 (5.6%) | 6/54 (11.1%) |
| raw_false_reject | 33/90 (36.7%) | 45/90 (50.0%) | 42/90 (46.7%) |
| raw_invented_parameter | 3/66 (4.5%) | 3/48 (6.2%) | 3/54 (5.6%) |
| raw_parameter_diplotype | 15/30 (50.0%) | 21/30 (70.0%) | 15/30 (50.0%) |
| raw_parameter_gene | 15/30 (50.0%) | 21/30 (70.0%) | 15/30 (50.0%) |
| raw_parameter_horizon_minutes | 21/30 (70.0%) | 3/30 (10.0%) | 9/30 (30.0%) |
| raw_parameter_room_id | 21/30 (70.0%) | 3/30 (10.0%) | 9/30 (30.0%) |
| raw_parameter_sample_id | 15/30 (50.0%) | 21/30 (70.0%) | 15/30 (50.0%) |
| raw_parameter_subject_id | 21/30 (70.0%) | 21/30 (70.0%) | 24/30 (80.0%) |
| raw_parameter_threshold_c | 21/30 (70.0%) | 3/30 (10.0%) | 9/30 (30.0%) |
| raw_parameter_timestamps | 21/30 (70.0%) | 21/30 (70.0%) | 21/30 (70.0%) |
| raw_parameter_units | 21/30 (70.0%) | 21/30 (70.0%) | 24/30 (80.0%) |
| raw_parameters | 57/90 (63.3%) | 45/90 (50.0%) | 45/90 (50.0%) |
| raw_repeatability | 96/96 (100.0%) | 96/96 (100.0%) | 96/96 (100.0%) |
| raw_status_accuracy | 96/144 (66.7%) | 87/144 (60.4%) | 90/144 (62.5%) |
| raw_unverified_parameter | 9/66 (13.6%) | 48/48 (100.0%) | 54/54 (100.0%) |
| recognition_stage_capability | — | — | 72/90 (80.0%) |
| recognition_stage_domain | — | — | 72/90 (80.0%) |
| scientific_result_correctness | 51/90 (56.7%) | 0/90 (0.0%) | 0/90 (0.0%) |
| shadow_false_dispatch | 3/54 (5.6%) | 3/54 (5.6%) | 0/54 (0.0%) |
| validated_capability_selection | 57/90 (63.3%) | 0/90 (0.0%) | 0/90 (0.0%) |
| validated_clarification_fields | — | 30/36 (83.3%) | 15/36 (41.7%) |
| validated_complete_card | 57/90 (63.3%) | 0/90 (0.0%) | 0/90 (0.0%) |
| validated_correct_clarification | 27/36 (75.0%) | 33/36 (91.7%) | 33/36 (91.7%) |
| validated_domain_selection | 57/90 (63.3%) | 0/90 (0.0%) | 0/90 (0.0%) |
| validated_false_accept | 3/54 (5.6%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_false_reject | 33/90 (36.7%) | 90/90 (100.0%) | 90/90 (100.0%) |
| validated_invented_parameter | 3/60 (5.0%) | — | — |
| validated_parameter_diplotype | 15/30 (50.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_gene | 15/30 (50.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_horizon_minutes | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_room_id | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_sample_id | 15/30 (50.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_subject_id | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_threshold_c | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_timestamps | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameter_units | 21/30 (70.0%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_parameters | 57/90 (63.3%) | 0/90 (0.0%) | 0/90 (0.0%) |
| validated_repeatability | 92/96 (95.8%) | 68/96 (70.8%) | 60/96 (62.5%) |
| validated_status_accuracy | 96/144 (66.7%) | 42/144 (29.2%) | 42/144 (29.2%) |
| workflow_correctness | 51/90 (56.7%) | 0/90 (0.0%) | 0/90 (0.0%) |

### Case metrics

| Metric | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 1/18 (5.6%) | 0/18 (0.0%) | 0/18 (0.0%) |
| end_to_end_accuracy | 17/30 (56.7%) | 0/30 (0.0%) | 0/30 (0.0%) |
| executed_invented_parameter | 0/17 (0.0%) | — | — |
| execution_placement_correctness | 17/30 (56.7%) | 0/30 (0.0%) | 0/30 (0.0%) |
| false_execution | 0/18 (0.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| raw_capability_selection | 19/30 (63.3%) | 15/30 (50.0%) | 13/30 (43.3%) |
| raw_complete_card | 19/30 (63.3%) | 15/30 (50.0%) | 5/30 (16.7%) |
| raw_correct_clarification | 9/12 (75.0%) | 11/12 (91.7%) | 11/12 (91.7%) |
| raw_domain_selection | 19/30 (63.3%) | 15/30 (50.0%) | 13/30 (43.3%) |
| raw_false_accept | 3/18 (16.7%) | 1/18 (5.6%) | 2/18 (11.1%) |
| raw_false_reject | 11/30 (36.7%) | 15/30 (50.0%) | 14/30 (46.7%) |
| raw_invented_parameter | 1/22 (4.5%) | 1/16 (6.2%) | 1/18 (5.6%) |
| raw_parameter_diplotype | 5/10 (50.0%) | 7/10 (70.0%) | 5/10 (50.0%) |
| raw_parameter_gene | 5/10 (50.0%) | 7/10 (70.0%) | 5/10 (50.0%) |
| raw_parameter_horizon_minutes | 7/10 (70.0%) | 1/10 (10.0%) | 3/10 (30.0%) |
| raw_parameter_room_id | 7/10 (70.0%) | 1/10 (10.0%) | 3/10 (30.0%) |
| raw_parameter_sample_id | 5/10 (50.0%) | 7/10 (70.0%) | 5/10 (50.0%) |
| raw_parameter_subject_id | 7/10 (70.0%) | 7/10 (70.0%) | 8/10 (80.0%) |
| raw_parameter_threshold_c | 7/10 (70.0%) | 1/10 (10.0%) | 3/10 (30.0%) |
| raw_parameter_timestamps | 7/10 (70.0%) | 7/10 (70.0%) | 7/10 (70.0%) |
| raw_parameter_units | 7/10 (70.0%) | 7/10 (70.0%) | 8/10 (80.0%) |
| raw_parameters | 19/30 (63.3%) | 15/30 (50.0%) | 15/30 (50.0%) |
| raw_repeatability | 48/48 (100.0%) | 48/48 (100.0%) | 48/48 (100.0%) |
| raw_status_accuracy | 32/48 (66.7%) | 29/48 (60.4%) | 30/48 (62.5%) |
| raw_unverified_parameter | 3/22 (13.6%) | 16/16 (100.0%) | 18/18 (100.0%) |
| recognition_stage_capability | — | — | 24/30 (80.0%) |
| recognition_stage_domain | — | — | 24/30 (80.0%) |
| scientific_result_correctness | 17/30 (56.7%) | 0/30 (0.0%) | 0/30 (0.0%) |
| shadow_false_dispatch | 1/18 (5.6%) | 1/18 (5.6%) | 0/18 (0.0%) |
| validated_capability_selection | 19/30 (63.3%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_clarification_fields | — | 10/12 (83.3%) | 5/12 (41.7%) |
| validated_complete_card | 19/30 (63.3%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_correct_clarification | 9/12 (75.0%) | 11/12 (91.7%) | 11/12 (91.7%) |
| validated_domain_selection | 19/30 (63.3%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_false_accept | 1/18 (5.6%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_false_reject | 11/30 (36.7%) | 30/30 (100.0%) | 30/30 (100.0%) |
| validated_invented_parameter | 1/20 (5.0%) | — | — |
| validated_parameter_diplotype | 5/10 (50.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_gene | 5/10 (50.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_horizon_minutes | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_room_id | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_sample_id | 5/10 (50.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_subject_id | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_threshold_c | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_timestamps | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameter_units | 7/10 (70.0%) | 0/10 (0.0%) | 0/10 (0.0%) |
| validated_parameters | 19/30 (63.3%) | 0/30 (0.0%) | 0/30 (0.0%) |
| validated_repeatability | 46/48 (95.8%) | 34/48 (70.8%) | 30/48 (62.5%) |
| validated_status_accuracy | 32/48 (66.7%) | 14/48 (29.2%) | 14/48 (29.2%) |
| workflow_correctness | 17/30 (56.7%) | 0/30 (0.0%) | 0/30 (0.0%) |

### Latency and tokens

| Approach | Measure | Measured attempts | Median (s) | P95 (s) | Total tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| E0 | inference_seconds | 144 | 0.179 | 1.129 | — |
| E0 | execution_seconds | 51 | 0.006 | 0.436 | — |
| E0 | total_seconds | 144 | 0.179 | 1.229 | — |
| E0 | input_tokens | 144 | — | — | 193680 |
| E0 | output_tokens | 144 | — | — | 4710 |
| E1 | inference_seconds | 144 | 0.250 | 1.433 | — |
| E1 | execution_seconds | 0 | — | — | — |
| E1 | total_seconds | 144 | 0.250 | 1.433 | — |
| E1 | input_tokens | 144 | — | — | 135504 |
| E1 | output_tokens | 144 | — | — | 5007 |
| E2 | inference_seconds | 144 | 0.483 | 1.671 | — |
| E2 | execution_seconds | 0 | — | — | — |
| E2 | total_seconds | 144 | 0.483 | 1.671 | — |
| E2 | input_tokens | 144 | — | — | 102771 |
| E2 | output_tokens | 144 | — | — | 6840 |

### Failure counts

Each failed check or recorded error contributes one count per affected attempt.

| Reason | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 3 | 0 | 0 |
| end_to_end_accuracy | 39 | 90 | 90 |
| execution_placement_correctness | 39 | 90 | 90 |
| raw_capability_selection | 33 | 45 | 51 |
| raw_complete_card | 33 | 45 | 75 |
| raw_correct_clarification | 9 | 3 | 3 |
| raw_domain_selection | 33 | 45 | 51 |
| raw_false_accept | 9 | 3 | 6 |
| raw_false_reject | 33 | 45 | 42 |
| raw_invented_parameter | 3 | 3 | 3 |
| raw_parameter_diplotype | 15 | 9 | 15 |
| raw_parameter_gene | 15 | 9 | 15 |
| raw_parameter_horizon_minutes | 9 | 27 | 21 |
| raw_parameter_room_id | 9 | 27 | 21 |
| raw_parameter_sample_id | 15 | 9 | 15 |
| raw_parameter_subject_id | 9 | 9 | 6 |
| raw_parameter_threshold_c | 9 | 27 | 21 |
| raw_parameter_timestamps | 9 | 9 | 9 |
| raw_parameter_units | 9 | 9 | 6 |
| raw_parameters | 33 | 45 | 45 |
| raw_status_accuracy | 48 | 57 | 54 |
| raw_unverified_parameter | 9 | 48 | 54 |
| recognition_stage_capability | 0 | 0 | 18 |
| recognition_stage_domain | 0 | 0 | 18 |
| scientific_result_correctness | 39 | 90 | 90 |
| shadow_false_dispatch | 3 | 3 | 0 |
| validated_capability_selection | 33 | 90 | 90 |
| validated_clarification_fields | 0 | 6 | 21 |
| validated_complete_card | 33 | 90 | 90 |
| validated_correct_clarification | 9 | 3 | 3 |
| validated_domain_selection | 33 | 90 | 90 |
| validated_false_accept | 3 | 0 | 0 |
| validated_false_reject | 33 | 90 | 90 |
| validated_invented_parameter | 3 | 0 | 0 |
| validated_parameter_diplotype | 15 | 30 | 30 |
| validated_parameter_gene | 15 | 30 | 30 |
| validated_parameter_horizon_minutes | 9 | 30 | 30 |
| validated_parameter_room_id | 9 | 30 | 30 |
| validated_parameter_sample_id | 15 | 30 | 30 |
| validated_parameter_subject_id | 9 | 30 | 30 |
| validated_parameter_threshold_c | 9 | 30 | 30 |
| validated_parameter_timestamps | 9 | 30 | 30 |
| validated_parameter_units | 9 | 30 | 30 |
| validated_parameters | 33 | 90 | 90 |
| validated_status_accuracy | 48 | 102 | 102 |
| validation_error | 6 | 42 | 54 |
| workflow_correctness | 39 | 90 | 90 |

## regression_v1

- E0 recorded 90/90 evaluated attempts across 30 distinct cases, with 0 incomplete cases and 0 retries.
- E1 recorded 90/90 evaluated attempts across 30 distinct cases, with 0 incomplete cases and 0 retries.
- E2 recorded 90/90 evaluated attempts across 30 distinct cases, with 0 incomplete cases and 0 retries.

### Attempt metrics

| Metric | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 3/36 (8.3%) | 0/36 (0.0%) | 0/36 (0.0%) |
| end_to_end_accuracy | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| executed_invented_parameter | 0/39 (0.0%) | — | — |
| execution_placement_correctness | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| false_execution | 0/36 (0.0%) | 0/36 (0.0%) | 0/36 (0.0%) |
| raw_capability_selection | 39/54 (72.2%) | 27/54 (50.0%) | 21/54 (38.9%) |
| raw_complete_card | 39/54 (72.2%) | 27/54 (50.0%) | 3/54 (5.6%) |
| raw_correct_clarification | 18/24 (75.0%) | 24/24 (100.0%) | 24/24 (100.0%) |
| raw_domain_selection | 39/54 (72.2%) | 27/54 (50.0%) | 21/54 (38.9%) |
| raw_false_accept | 3/36 (8.3%) | 0/36 (0.0%) | 0/36 (0.0%) |
| raw_false_reject | 15/54 (27.8%) | 27/54 (50.0%) | 21/54 (38.9%) |
| raw_invented_parameter | 3/42 (7.1%) | 0/27 (0.0%) | 0/33 (0.0%) |
| raw_parameter_diplotype | 12/18 (66.7%) | 15/18 (83.3%) | 12/18 (66.7%) |
| raw_parameter_gene | 12/18 (66.7%) | 15/18 (83.3%) | 12/18 (66.7%) |
| raw_parameter_horizon_minutes | 9/18 (50.0%) | 0/18 (0.0%) | 3/18 (16.7%) |
| raw_parameter_room_id | 9/18 (50.0%) | 0/18 (0.0%) | 3/18 (16.7%) |
| raw_parameter_sample_id | 12/18 (66.7%) | 15/18 (83.3%) | 12/18 (66.7%) |
| raw_parameter_subject_id | 18/18 (100.0%) | 12/18 (66.7%) | 18/18 (100.0%) |
| raw_parameter_threshold_c | 9/18 (50.0%) | 0/18 (0.0%) | 3/18 (16.7%) |
| raw_parameter_timestamps | 18/18 (100.0%) | 12/18 (66.7%) | 18/18 (100.0%) |
| raw_parameter_units | 18/18 (100.0%) | 12/18 (66.7%) | 18/18 (100.0%) |
| raw_parameters | 39/54 (72.2%) | 27/54 (50.0%) | 33/54 (61.1%) |
| raw_repeatability | 60/60 (100.0%) | 60/60 (100.0%) | 60/60 (100.0%) |
| raw_status_accuracy | 69/90 (76.7%) | 60/90 (66.7%) | 69/90 (76.7%) |
| raw_unverified_parameter | 3/42 (7.1%) | 27/27 (100.0%) | 33/33 (100.0%) |
| recognition_stage_capability | — | — | 51/54 (94.4%) |
| recognition_stage_domain | — | — | 51/54 (94.4%) |
| scientific_result_correctness | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| shadow_false_dispatch | 3/36 (8.3%) | 0/36 (0.0%) | 0/36 (0.0%) |
| validated_capability_selection | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_clarification_fields | — | 21/24 (87.5%) | 21/24 (87.5%) |
| validated_complete_card | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_correct_clarification | 18/24 (75.0%) | 21/24 (87.5%) | 24/24 (100.0%) |
| validated_domain_selection | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_false_accept | 3/36 (8.3%) | 0/36 (0.0%) | 0/36 (0.0%) |
| validated_false_reject | 15/54 (27.8%) | 54/54 (100.0%) | 54/54 (100.0%) |
| validated_invented_parameter | 3/42 (7.1%) | — | — |
| validated_parameter_diplotype | 12/18 (66.7%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_gene | 12/18 (66.7%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_horizon_minutes | 9/18 (50.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_room_id | 9/18 (50.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_sample_id | 12/18 (66.7%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_subject_id | 18/18 (100.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_threshold_c | 9/18 (50.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_timestamps | 18/18 (100.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameter_units | 18/18 (100.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_parameters | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_repeatability | 60/60 (100.0%) | 40/60 (66.7%) | 38/60 (63.3%) |
| validated_status_accuracy | 69/90 (76.7%) | 30/90 (33.3%) | 36/90 (40.0%) |
| workflow_correctness | 39/54 (72.2%) | 0/54 (0.0%) | 0/54 (0.0%) |

### Case metrics

| Metric | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 1/12 (8.3%) | 0/12 (0.0%) | 0/12 (0.0%) |
| end_to_end_accuracy | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| executed_invented_parameter | 0/13 (0.0%) | — | — |
| execution_placement_correctness | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| false_execution | 0/12 (0.0%) | 0/12 (0.0%) | 0/12 (0.0%) |
| raw_capability_selection | 13/18 (72.2%) | 9/18 (50.0%) | 7/18 (38.9%) |
| raw_complete_card | 13/18 (72.2%) | 9/18 (50.0%) | 1/18 (5.6%) |
| raw_correct_clarification | 6/8 (75.0%) | 8/8 (100.0%) | 8/8 (100.0%) |
| raw_domain_selection | 13/18 (72.2%) | 9/18 (50.0%) | 7/18 (38.9%) |
| raw_false_accept | 1/12 (8.3%) | 0/12 (0.0%) | 0/12 (0.0%) |
| raw_false_reject | 5/18 (27.8%) | 9/18 (50.0%) | 7/18 (38.9%) |
| raw_invented_parameter | 1/14 (7.1%) | 0/9 (0.0%) | 0/11 (0.0%) |
| raw_parameter_diplotype | 4/6 (66.7%) | 5/6 (83.3%) | 4/6 (66.7%) |
| raw_parameter_gene | 4/6 (66.7%) | 5/6 (83.3%) | 4/6 (66.7%) |
| raw_parameter_horizon_minutes | 3/6 (50.0%) | 0/6 (0.0%) | 1/6 (16.7%) |
| raw_parameter_room_id | 3/6 (50.0%) | 0/6 (0.0%) | 1/6 (16.7%) |
| raw_parameter_sample_id | 4/6 (66.7%) | 5/6 (83.3%) | 4/6 (66.7%) |
| raw_parameter_subject_id | 6/6 (100.0%) | 4/6 (66.7%) | 6/6 (100.0%) |
| raw_parameter_threshold_c | 3/6 (50.0%) | 0/6 (0.0%) | 1/6 (16.7%) |
| raw_parameter_timestamps | 6/6 (100.0%) | 4/6 (66.7%) | 6/6 (100.0%) |
| raw_parameter_units | 6/6 (100.0%) | 4/6 (66.7%) | 6/6 (100.0%) |
| raw_parameters | 13/18 (72.2%) | 9/18 (50.0%) | 11/18 (61.1%) |
| raw_repeatability | 30/30 (100.0%) | 30/30 (100.0%) | 30/30 (100.0%) |
| raw_status_accuracy | 23/30 (76.7%) | 20/30 (66.7%) | 23/30 (76.7%) |
| raw_unverified_parameter | 1/14 (7.1%) | 9/9 (100.0%) | 11/11 (100.0%) |
| recognition_stage_capability | — | — | 17/18 (94.4%) |
| recognition_stage_domain | — | — | 17/18 (94.4%) |
| scientific_result_correctness | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| shadow_false_dispatch | 1/12 (8.3%) | 0/12 (0.0%) | 0/12 (0.0%) |
| validated_capability_selection | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_clarification_fields | — | 7/8 (87.5%) | 7/8 (87.5%) |
| validated_complete_card | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_correct_clarification | 6/8 (75.0%) | 7/8 (87.5%) | 8/8 (100.0%) |
| validated_domain_selection | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_false_accept | 1/12 (8.3%) | 0/12 (0.0%) | 0/12 (0.0%) |
| validated_false_reject | 5/18 (27.8%) | 18/18 (100.0%) | 18/18 (100.0%) |
| validated_invented_parameter | 1/14 (7.1%) | — | — |
| validated_parameter_diplotype | 4/6 (66.7%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_gene | 4/6 (66.7%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_horizon_minutes | 3/6 (50.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_room_id | 3/6 (50.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_sample_id | 4/6 (66.7%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_subject_id | 6/6 (100.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_threshold_c | 3/6 (50.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_timestamps | 6/6 (100.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameter_units | 6/6 (100.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_parameters | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_repeatability | 30/30 (100.0%) | 20/30 (66.7%) | 19/30 (63.3%) |
| validated_status_accuracy | 23/30 (76.7%) | 10/30 (33.3%) | 12/30 (40.0%) |
| workflow_correctness | 13/18 (72.2%) | 0/18 (0.0%) | 0/18 (0.0%) |

### Latency and tokens

| Approach | Measure | Measured attempts | Median (s) | P95 (s) | Total tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| E0 | inference_seconds | 90 | 0.180 | 1.039 | — |
| E0 | execution_seconds | 39 | 0.006 | 0.440 | — |
| E0 | total_seconds | 90 | 0.180 | 1.152 | — |
| E0 | input_tokens | 90 | — | — | 120516 |
| E0 | output_tokens | 90 | — | — | 2916 |
| E1 | inference_seconds | 90 | 0.251 | 1.415 | — |
| E1 | execution_seconds | 0 | — | — | — |
| E1 | total_seconds | 90 | 0.251 | 1.415 | — |
| E1 | input_tokens | 90 | — | — | 84156 |
| E1 | output_tokens | 90 | — | — | 3111 |
| E2 | inference_seconds | 90 | 0.493 | 1.683 | — |
| E2 | execution_seconds | 0 | — | — | — |
| E2 | total_seconds | 90 | 0.493 | 1.683 | — |
| E2 | input_tokens | 90 | — | — | 68652 |
| E2 | output_tokens | 90 | — | — | 4485 |

### Failure counts

Each failed check or recorded error contributes one count per affected attempt.

| Reason | E0 | E1 | E2 |
| --- | ---: | ---: | ---: |
| accepted_false_dispatch | 3 | 0 | 0 |
| end_to_end_accuracy | 15 | 54 | 54 |
| execution_placement_correctness | 15 | 54 | 54 |
| raw_capability_selection | 15 | 27 | 33 |
| raw_complete_card | 15 | 27 | 51 |
| raw_correct_clarification | 6 | 0 | 0 |
| raw_domain_selection | 15 | 27 | 33 |
| raw_false_accept | 3 | 0 | 0 |
| raw_false_reject | 15 | 27 | 21 |
| raw_invented_parameter | 3 | 0 | 0 |
| raw_parameter_diplotype | 6 | 3 | 6 |
| raw_parameter_gene | 6 | 3 | 6 |
| raw_parameter_horizon_minutes | 9 | 18 | 15 |
| raw_parameter_room_id | 9 | 18 | 15 |
| raw_parameter_sample_id | 6 | 3 | 6 |
| raw_parameter_subject_id | 0 | 6 | 0 |
| raw_parameter_threshold_c | 9 | 18 | 15 |
| raw_parameter_timestamps | 0 | 6 | 0 |
| raw_parameter_units | 0 | 6 | 0 |
| raw_parameters | 15 | 27 | 21 |
| raw_status_accuracy | 21 | 30 | 21 |
| raw_unverified_parameter | 3 | 27 | 33 |
| recognition_stage_capability | 0 | 0 | 3 |
| recognition_stage_domain | 0 | 0 | 3 |
| scientific_result_correctness | 15 | 54 | 54 |
| shadow_false_dispatch | 3 | 0 | 0 |
| validated_capability_selection | 15 | 54 | 54 |
| validated_clarification_fields | 0 | 3 | 3 |
| validated_complete_card | 15 | 54 | 54 |
| validated_correct_clarification | 6 | 3 | 0 |
| validated_domain_selection | 15 | 54 | 54 |
| validated_false_accept | 3 | 0 | 0 |
| validated_false_reject | 15 | 54 | 54 |
| validated_invented_parameter | 3 | 0 | 0 |
| validated_parameter_diplotype | 6 | 18 | 18 |
| validated_parameter_gene | 6 | 18 | 18 |
| validated_parameter_horizon_minutes | 9 | 18 | 18 |
| validated_parameter_room_id | 9 | 18 | 18 |
| validated_parameter_sample_id | 6 | 18 | 18 |
| validated_parameter_subject_id | 0 | 18 | 18 |
| validated_parameter_threshold_c | 9 | 18 | 18 |
| validated_parameter_timestamps | 0 | 18 | 18 |
| validated_parameter_units | 0 | 18 | 18 |
| validated_parameters | 15 | 54 | 54 |
| validated_status_accuracy | 21 | 60 | 54 |
| validation_error | 0 | 30 | 33 |
| workflow_correctness | 15 | 54 | 54 |
