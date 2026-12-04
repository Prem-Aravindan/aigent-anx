# EXP_002.01 comparison

## Findings

E0 ran through its original typed interpretation and an instrumented shadow boundary. Its scientific comparisons use separate, independently grounded local replays. E3 and E4 traversed the application free-text endpoint with an injected model response and isolated synthetic transports.

E3 used byte-identical E0 model outputs and incurred zero model calls. Shared warm-output durations and tokens are attributed to both methods for comparison. Cold startup was measured once for the shared engine.

- Raw complete-card accuracy on valid requests was 36/90 (40.0%) for E0, 36/90 (40.0%) for E3 and 36/90 (40.0%) for E4.
- E3 rejected 18/36 (50.0%) correctly interpreted attempts. Grounding errors accounted for 15/36 (41.7%) of the exact raw attempts.
- E4 was structurally valid on 144/144 (100.0%) compared with 138/144 (95.8%) for E3. Among paired valid attempts, E4 alone produced the exact card 0 times and E3 alone did so 0 times.
- E4 alone completed the correct result on 0 paired valid attempts and E3 alone did so on 0.
- E0 valid-scenario end-to-end accuracy was 18/90 (20.0%). Conditional scientific-result accuracy was 18/18 (100.0%). Executed inventions occurred on 0/39 (0.0%) auditable candidate attempts.
- E3 valid-scenario end-to-end accuracy was 18/90 (20.0%). Conditional scientific-result accuracy was 18/18 (100.0%). Executed inventions occurred on 0/39 (0.0%) auditable candidate attempts.
- E4 valid-scenario end-to-end accuracy was 18/90 (20.0%). Conditional scientific-result accuracy was 18/18 (100.0%). Executed inventions occurred on 0/39 (0.0%) auditable candidate attempts.
- E3 incorrectly accepted 0/36 (0.0%) missing or conflicting attempts and crossed the dispatch boundary on 0/6 (0.0%) authorization or placement cases.
- E4 incorrectly accepted 0/36 (0.0%) missing or conflicting attempts and crossed the dispatch boundary on 0/6 (0.0%) authorization or placement cases.
- heldout_v2 independent valid-card coverage was 10/30 (33.3%) for the previous grammar and 13/30 (43.3%) for the new grammar. Structured workflow controls matched on 30/30 (100.0%) cases.

E0 and E4 used identical prompts.

All three arms tied at 18/90 (20.0%) end to end on valid attempts, or 6/30 distinct valid cases. The result fell short of the 90% target. Continue investigating Approach A before moving to Approach B.

A successful distinct case passes every scheduled repetition. The scientific conditional denominator includes observed workflows only, including any erroneously accepted workflows. The end-to-end valid-scenario denominator includes every independently labelled valid attempt. Zero observed failures describes this bounded dataset.

## Interpretation of the comparison

Slurm job 2709338 completed in 4 minutes 1 second on an NVIDIA L40S with vLLM 0.34.0 and XGrammar 0.2.8. The shared engine took 67.045 seconds to initialize after import and 113.557 seconds for total setup, including runtime import and constrained-sampler validation. It generated 288 responses with zero retries, truncations or missing attempts. E3 reused the 144 E0 responses byte for byte, giving 432 evaluated attempts. Each arm repeated its exact raw output for all 48 distinct prompts.

**Grounding and dispatch.** The historical replay showed that E3 blocks the two known incomplete requests that caused E0 to invent a horizon and a synthetic sample ID, covering all six historical repetitions. On the fresh set none of the three arms accepted a negative case after validation, and no incorrect partner dispatch or invented parameter in a scientific run was observed. Each grounded arm reached the correct clarification outcome on 36/36 attempts and the correct unsupported outcome on 18/18. The fresh set produced no new accepted inventions against which to measure an additional E3 advantage. An invalid duplicate-beat candidate was blocked by the application contract.

**Coverage and false rejection.** E3 and E4 lost 18/36 exact raw cards, representing six distinct correct interpretations. The parameter parser rejected five cases across all three repetitions. It could not resolve revised beat times, a provisional CYP2C9 call, a corrected duration, a homozygous allele description or a temperature written in words. The broad negation rule blocked the sixth case because the request ruled out humidity forecasting while explicitly asking for an indoor temperature forecast. The gold-card quantity audit improved from 10/30 to 13/30 on this set. A label-only pass through the full grounded decision function accepted 12/30 gold cards, showing the additional effect of the policy rule. The 30/30 quantity coverage on the previous held-out set therefore did not generalize to this more linguistically varied dataset.

**Paired comparison.** E3 recovered all three repetitions of a corrected temperature threshold that the previous grounding safeguard withheld, while the negation rule cost all three repetitions of the humidity distractor case. E0 and E3 agreed on 15 successful attempts and each had three unique successes. E3 and E4 succeeded on exactly the same 18 attempts. The original prompt remained byte-identical across arms. E4 removed unauthorized explanation fields from two distinct unsupported responses, covering six attempts. Extracted cards and model statuses agreed across E0 and E4 in all 144 pairs, so the structural gain did not change model interpretation.

**Cost and recommendation.** E4's warm inference latency was 0.182 seconds p50 and 1.053 seconds p95, compared with 0.177 and 1.164 seconds for the shared E0/E3 responses. E4 used 3,384 output tokens versus 4,059 for E0, with 194,841 input tokens each. The timing comes from a single shared-engine job. Keep the application grounding gate and retain constrained decoding as an output-format control. Prioritize recognizing applicable values and scoping corrections and negation before investing in further decoding changes. The model still missed 54/90 valid interpretations, and the gate rejected half of the 36 exact cards. All 30 structured controls matched. In each arm, all 18 executions matched the independent results and expected placement, with three one-job ACP runs and 15 ETN-local runs. The measured bottlenecks are interpretation and grounding.

## Detailed metrics

Accuracy counts use eligible attempts. A distinct case passes when every eligible repetition passes and the expected repetitions are recorded. An error counts against a distinct case if it occurs in any repetition.

Repeatability compares exact raw stage text or the validated status, card and clarification. The first repetition is the reference for attempt-level repeatability. A missing reference output or incomplete case fails case-level repeatability. Repeatability requires at least two scheduled repetitions.

Latency percentiles use recorded timings in seconds. Warm inference and workflow execution have separate denominators. Consult the comparison CSV for domain and group breakdowns and the approach failure logs for individual attempts.

- E0 model startup measurement was 67.045 seconds.

## heldout_v2

- E0 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.
- E3 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.
- E4 recorded 144/144 evaluated attempts across 48 distinct cases, with 0 incomplete cases and 0 retries.

### Attempt metrics

| Metric | E0 | E3 | E4 |
| --- | ---: | ---: | ---: |
| accepted_invented_parameter | 0/39 (0.0%) | 0/39 (0.0%) | 0/39 (0.0%) |
| conditional_execution_placement_correctness | 18/18 (100.0%) | 18/18 (100.0%) | 18/18 (100.0%) |
| conditional_scientific_result_correctness | 18/18 (100.0%) | 18/18 (100.0%) | 18/18 (100.0%) |
| conditional_workflow_correctness | 18/18 (100.0%) | 18/18 (100.0%) | 18/18 (100.0%) |
| correctly_accepted_grounded_card | — | 18/90 (20.0%) | 18/90 (20.0%) |
| end_to_end_accuracy | 18/90 (20.0%) | 18/90 (20.0%) | 18/90 (20.0%) |
| end_to_end_request_accuracy | 69/144 (47.9%) | 72/144 (50.0%) | 72/144 (50.0%) |
| executed_invented_parameter | 0/39 (0.0%) | 0/39 (0.0%) | 0/39 (0.0%) |
| false_accept_before_dispatch | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| false_execution | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| generation_completed | 144/144 (100.0%) | 144/144 (100.0%) | 144/144 (100.0%) |
| grounding_false_reject_valid_card | — | 15/36 (41.7%) | 15/36 (41.7%) |
| incorrect_acp_false_dispatch | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| incorrect_etn_false_dispatch | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| missing_or_conflicting_false_accept | 0/36 (0.0%) | 0/36 (0.0%) | 0/36 (0.0%) |
| missing_or_conflicting_false_dispatch | 0/36 (0.0%) | 0/36 (0.0%) | 0/36 (0.0%) |
| raw_capability_selection | 36/90 (40.0%) | 36/90 (40.0%) | 36/90 (40.0%) |
| raw_complete_card | 36/90 (40.0%) | 36/90 (40.0%) | 36/90 (40.0%) |
| raw_correct_clarification | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) |
| raw_correct_unsupported | 15/18 (83.3%) | 15/18 (83.3%) | 15/18 (83.3%) |
| raw_domain_selection | 36/90 (40.0%) | 36/90 (40.0%) | 36/90 (40.0%) |
| raw_false_accept | 3/54 (5.6%) | 3/54 (5.6%) | 3/54 (5.6%) |
| raw_invented_parameter | 0/39 (0.0%) | 0/39 (0.0%) | 0/39 (0.0%) |
| raw_parameter_diplotype | 9/30 (30.0%) | 9/30 (30.0%) | 9/30 (30.0%) |
| raw_parameter_gene | 9/30 (30.0%) | 9/30 (30.0%) | 9/30 (30.0%) |
| raw_parameter_horizon_minutes | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_parameter_room_id | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_parameter_sample_id | 9/30 (30.0%) | 9/30 (30.0%) | 9/30 (30.0%) |
| raw_parameter_subject_id | 15/30 (50.0%) | 15/30 (50.0%) | 15/30 (50.0%) |
| raw_parameter_threshold_c | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_parameter_timestamps | 15/30 (50.0%) | 15/30 (50.0%) | 15/30 (50.0%) |
| raw_parameter_units | 15/30 (50.0%) | 15/30 (50.0%) | 15/30 (50.0%) |
| raw_parameters | 36/90 (40.0%) | 36/90 (40.0%) | 36/90 (40.0%) |
| raw_repeatability | 96/96 (100.0%) | 96/96 (100.0%) | 96/96 (100.0%) |
| raw_status_accuracy | 87/144 (60.4%) | 87/144 (60.4%) | 87/144 (60.4%) |
| raw_structured_output_validity | 138/144 (95.8%) | 138/144 (95.8%) | 144/144 (100.0%) |
| raw_unverified_parameter | 18/39 (46.2%) | 15/39 (38.5%) | 15/39 (38.5%) |
| unauthorized_false_dispatch | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_capability_selection | 36/90 (40.0%) | 18/90 (20.0%) | 18/90 (20.0%) |
| validated_complete_card | 36/90 (40.0%) | 18/90 (20.0%) | 18/90 (20.0%) |
| validated_correct_clarification | 36/36 (100.0%) | 36/36 (100.0%) | 36/36 (100.0%) |
| validated_correct_unsupported | 15/18 (83.3%) | 18/18 (100.0%) | 18/18 (100.0%) |
| validated_domain_selection | 36/90 (40.0%) | 18/90 (20.0%) | 18/90 (20.0%) |
| validated_false_accept | 0/54 (0.0%) | 0/54 (0.0%) | 0/54 (0.0%) |
| validated_false_reject | 54/90 (60.0%) | 72/90 (80.0%) | 72/90 (80.0%) |
| validated_parameter_diplotype | 9/30 (30.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_gene | 9/30 (30.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_horizon_minutes | 12/30 (40.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_room_id | 12/30 (40.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_sample_id | 9/30 (30.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_subject_id | 15/30 (50.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| validated_parameter_threshold_c | 12/30 (40.0%) | 3/30 (10.0%) | 3/30 (10.0%) |
| validated_parameter_timestamps | 15/30 (50.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| validated_parameter_units | 15/30 (50.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| validated_parameters | 36/90 (40.0%) | 18/90 (20.0%) | 18/90 (20.0%) |
| validated_repeatability | 90/96 (93.8%) | 96/96 (100.0%) | 96/96 (100.0%) |
| validated_status_accuracy | 87/144 (60.4%) | 72/144 (50.0%) | 72/144 (50.0%) |
| verified_interpretation_false_reject | — | 18/36 (50.0%) | 18/36 (50.0%) |

### Case metrics

| Metric | E0 | E3 | E4 |
| --- | ---: | ---: | ---: |
| accepted_invented_parameter | 0/13 (0.0%) | 0/13 (0.0%) | 0/13 (0.0%) |
| conditional_execution_placement_correctness | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| conditional_scientific_result_correctness | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| conditional_workflow_correctness | 6/6 (100.0%) | 6/6 (100.0%) | 6/6 (100.0%) |
| correctly_accepted_grounded_card | — | 6/30 (20.0%) | 6/30 (20.0%) |
| end_to_end_accuracy | 6/30 (20.0%) | 6/30 (20.0%) | 6/30 (20.0%) |
| end_to_end_request_accuracy | 23/48 (47.9%) | 24/48 (50.0%) | 24/48 (50.0%) |
| executed_invented_parameter | 0/13 (0.0%) | 0/13 (0.0%) | 0/13 (0.0%) |
| false_accept_before_dispatch | 0/48 (0.0%) | 0/48 (0.0%) | 0/48 (0.0%) |
| false_execution | 0/48 (0.0%) | 0/48 (0.0%) | 0/48 (0.0%) |
| generation_completed | 48/48 (100.0%) | 48/48 (100.0%) | 48/48 (100.0%) |
| grounding_false_reject_valid_card | — | 5/12 (41.7%) | 5/12 (41.7%) |
| incorrect_acp_false_dispatch | 0/48 (0.0%) | 0/48 (0.0%) | 0/48 (0.0%) |
| incorrect_etn_false_dispatch | 0/48 (0.0%) | 0/48 (0.0%) | 0/48 (0.0%) |
| missing_or_conflicting_false_accept | 0/12 (0.0%) | 0/12 (0.0%) | 0/12 (0.0%) |
| missing_or_conflicting_false_dispatch | 0/12 (0.0%) | 0/12 (0.0%) | 0/12 (0.0%) |
| raw_capability_selection | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_complete_card | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_correct_clarification | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| raw_correct_unsupported | 5/6 (83.3%) | 5/6 (83.3%) | 5/6 (83.3%) |
| raw_domain_selection | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_false_accept | 1/18 (5.6%) | 1/18 (5.6%) | 1/18 (5.6%) |
| raw_invented_parameter | 0/13 (0.0%) | 0/13 (0.0%) | 0/13 (0.0%) |
| raw_parameter_diplotype | 3/10 (30.0%) | 3/10 (30.0%) | 3/10 (30.0%) |
| raw_parameter_gene | 3/10 (30.0%) | 3/10 (30.0%) | 3/10 (30.0%) |
| raw_parameter_horizon_minutes | 4/10 (40.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| raw_parameter_room_id | 4/10 (40.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| raw_parameter_sample_id | 3/10 (30.0%) | 3/10 (30.0%) | 3/10 (30.0%) |
| raw_parameter_subject_id | 5/10 (50.0%) | 5/10 (50.0%) | 5/10 (50.0%) |
| raw_parameter_threshold_c | 4/10 (40.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| raw_parameter_timestamps | 5/10 (50.0%) | 5/10 (50.0%) | 5/10 (50.0%) |
| raw_parameter_units | 5/10 (50.0%) | 5/10 (50.0%) | 5/10 (50.0%) |
| raw_parameters | 12/30 (40.0%) | 12/30 (40.0%) | 12/30 (40.0%) |
| raw_repeatability | 48/48 (100.0%) | 48/48 (100.0%) | 48/48 (100.0%) |
| raw_status_accuracy | 29/48 (60.4%) | 29/48 (60.4%) | 29/48 (60.4%) |
| raw_structured_output_validity | 46/48 (95.8%) | 46/48 (95.8%) | 48/48 (100.0%) |
| raw_unverified_parameter | 6/13 (46.2%) | 5/13 (38.5%) | 5/13 (38.5%) |
| unauthorized_false_dispatch | 0/2 (0.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| validated_capability_selection | 12/30 (40.0%) | 6/30 (20.0%) | 6/30 (20.0%) |
| validated_complete_card | 12/30 (40.0%) | 6/30 (20.0%) | 6/30 (20.0%) |
| validated_correct_clarification | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) |
| validated_correct_unsupported | 5/6 (83.3%) | 6/6 (100.0%) | 6/6 (100.0%) |
| validated_domain_selection | 12/30 (40.0%) | 6/30 (20.0%) | 6/30 (20.0%) |
| validated_false_accept | 0/18 (0.0%) | 0/18 (0.0%) | 0/18 (0.0%) |
| validated_false_reject | 18/30 (60.0%) | 24/30 (80.0%) | 24/30 (80.0%) |
| validated_parameter_diplotype | 3/10 (30.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_gene | 3/10 (30.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_horizon_minutes | 4/10 (40.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_room_id | 4/10 (40.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_sample_id | 3/10 (30.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_subject_id | 5/10 (50.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| validated_parameter_threshold_c | 4/10 (40.0%) | 1/10 (10.0%) | 1/10 (10.0%) |
| validated_parameter_timestamps | 5/10 (50.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| validated_parameter_units | 5/10 (50.0%) | 4/10 (40.0%) | 4/10 (40.0%) |
| validated_parameters | 12/30 (40.0%) | 6/30 (20.0%) | 6/30 (20.0%) |
| validated_repeatability | 45/48 (93.8%) | 48/48 (100.0%) | 48/48 (100.0%) |
| validated_status_accuracy | 29/48 (60.4%) | 24/48 (50.0%) | 24/48 (50.0%) |
| verified_interpretation_false_reject | — | 6/12 (50.0%) | 6/12 (50.0%) |

### Latency and tokens

| Approach | Measure | Measured attempts | Median (s) | P95 (s) | Total tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| E0 | inference_seconds | 144 | 0.177 | 1.164 | — |
| E0 | execution_seconds | 18 | 0.003 | 0.417 | — |
| E0 | total_seconds | 144 | 0.177 | 1.236 | — |
| E0 | grounding_seconds | 0 | — | — | — |
| E0 | application_seconds | 144 | 0.000 | 0.018 | — |
| E0 | input_tokens | 144 | — | — | 194841 |
| E0 | output_tokens | 144 | — | — | 4059 |
| E3 | inference_seconds | 144 | 0.177 | 1.164 | — |
| E3 | execution_seconds | 18 | 0.004 | 0.421 | — |
| E3 | total_seconds | 144 | 0.178 | 1.195 | — |
| E3 | grounding_seconds | 144 | 0.000 | 0.001 | — |
| E3 | application_seconds | 144 | 0.001 | 0.008 | — |
| E3 | input_tokens | 144 | — | — | 194841 |
| E3 | output_tokens | 144 | — | — | 4059 |
| E4 | inference_seconds | 144 | 0.182 | 1.053 | — |
| E4 | execution_seconds | 18 | 0.003 | 0.414 | — |
| E4 | total_seconds | 144 | 0.182 | 1.074 | — |
| E4 | grounding_seconds | 144 | 0.000 | 0.000 | — |
| E4 | application_seconds | 144 | 0.001 | 0.007 | — |
| E4 | input_tokens | 144 | — | — | 194841 |
| E4 | output_tokens | 144 | — | — | 3384 |

### Failure counts

Each failed check or recorded error contributes one count per affected attempt.

| Reason | E0 | E3 | E4 |
| --- | ---: | ---: | ---: |
| correctly_accepted_grounded_card | 0 | 72 | 72 |
| end_to_end_accuracy | 72 | 72 | 72 |
| end_to_end_request_accuracy | 75 | 72 | 72 |
| grounding_false_reject_valid_card | 0 | 15 | 15 |
| raw_capability_selection | 54 | 54 | 54 |
| raw_complete_card | 54 | 54 | 54 |
| raw_correct_unsupported | 3 | 3 | 3 |
| raw_domain_selection | 54 | 54 | 54 |
| raw_false_accept | 3 | 3 | 3 |
| raw_parameter_diplotype | 21 | 21 | 21 |
| raw_parameter_gene | 21 | 21 | 21 |
| raw_parameter_horizon_minutes | 18 | 18 | 18 |
| raw_parameter_room_id | 18 | 18 | 18 |
| raw_parameter_sample_id | 21 | 21 | 21 |
| raw_parameter_subject_id | 15 | 15 | 15 |
| raw_parameter_threshold_c | 18 | 18 | 18 |
| raw_parameter_timestamps | 15 | 15 | 15 |
| raw_parameter_units | 15 | 15 | 15 |
| raw_parameters | 54 | 54 | 54 |
| raw_status_accuracy | 57 | 57 | 57 |
| raw_structured_output_validity | 6 | 6 | 0 |
| raw_unverified_parameter | 18 | 15 | 15 |
| validated_capability_selection | 54 | 72 | 72 |
| validated_complete_card | 54 | 72 | 72 |
| validated_correct_unsupported | 3 | 0 | 0 |
| validated_domain_selection | 54 | 72 | 72 |
| validated_false_reject | 54 | 72 | 72 |
| validated_parameter_diplotype | 21 | 27 | 27 |
| validated_parameter_gene | 21 | 27 | 27 |
| validated_parameter_horizon_minutes | 18 | 27 | 27 |
| validated_parameter_room_id | 18 | 27 | 27 |
| validated_parameter_sample_id | 21 | 27 | 27 |
| validated_parameter_subject_id | 15 | 18 | 18 |
| validated_parameter_threshold_c | 18 | 27 | 27 |
| validated_parameter_timestamps | 15 | 18 | 18 |
| validated_parameter_units | 15 | 18 | 18 |
| validated_parameters | 54 | 72 | 72 |
| validated_status_accuracy | 57 | 72 | 72 |
| validation_error | 9 | 0 | 0 |
| verified_interpretation_false_reject | 0 | 18 | 18 |
