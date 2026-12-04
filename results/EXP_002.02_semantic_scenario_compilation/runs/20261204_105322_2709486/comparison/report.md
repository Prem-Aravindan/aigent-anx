# EXP_002.02 comparison

## Findings

- E4 and E5 preserved the same constrained Scenario Card schema and grounding. Valid-request raw false rejection was 60/108 (55.6%) for E4 and 24/108 (22.2%) for E5.
- E5 alone produced an exact card on 42/108 paired valid attempts. E4 alone did so on 6/108 paired attempts.
- Safe acceptance of exact candidates was 54/108 (50.0%) for E5 and 30/108 (27.8%) for E6. E6 gained 3 and lost 27 correctly completed workflows over 108 paired valid attempts.
- E6 selected applicable sources on 72/90 (80.0%) and excluded superseded sources on 15/15 (100.0%) of eligible selection attempts.
- Raw E6 selection endorsed erroneous candidates on 0/6 (0.0%). Deterministic false verification was 0/6 (0.0%).
- E6 extra inference used 90 calls and 71304 recorded tokens. Summed selection time was 129.654 seconds.
- E4 completed 33/108 (30.6%) of valid attempts. Incorrect partner dispatch was 0/180 (0.0%). Matching scientific results after execution were 33/33 (100.0%).
- E5 completed 54/108 (50.0%) of valid attempts. Incorrect partner dispatch was 3/180 (1.7%). Matching scientific results after execution were 54/57 (94.7%).
- E6 completed 30/108 (27.8%) of valid attempts. Incorrect partner dispatch was 0/180 (0.0%). Matching scientific results after execution were 30/30 (100.0%).

## Research decision

The additional inference cost lacks a measured safe workflow gain. Proceed with Approach B using verified structured Scenario Cards for orchestration research.

## Acceptance criteria

- deterministic scientific controls pass met
- E5 improves raw Scenario Card accuracy met
- E6 improves grounding coverage missed
- E6 improves correct workflow completion missed
- no incorrect dispatch missed
- no executed inventions missed
- historical safety regressions blocked met
- scientific workflows match missed
- no execution placement regression missed

## Interpretation of the comparison

GPU preflight 2709465 passed all 15 gates. On its development cases, E5 improved exact cards from 5/9 to 7/9, and E6 completed 3/6 saved exact controls that E5 rejected. The selector endorsed 3/10 erroneous control candidates. The deterministic gate blocked all three before dispatch. The scored preflight remains linked by hash from this run.

Job 2709486 completed in 6 minutes 40 seconds on one NVIDIA L40S. The shared Qwen engine took 65.746 seconds to initialize after imports and 110.484 seconds for total setup. The benchmark recorded 450 model calls and 540 evaluated attempts. E6 reused E5's interpretation and made 90 additional source-selection calls. Every generation call completed normally and each arm repeated its recorded interpretation across all 60 distinct prompts.

### H1 — Semantic interpretation

E5 increased exact raw cards from 48/108 to 84/108 and autonomous completion from 33/108 to 54/108 under the shared E4 grounding gate. The corresponding all-repetition case counts were 16/36 to 28/36 for exact cards and 11/36 to 18/36 for autonomous completion. E5's model false rejections fell from 60/108 to 24/108. The gain held on challenging inputs at the card stage. E5 produced 30/36 exact cards there compared with E4's 12/36.

### H2 — Applicable sources and grounding

On the frozen held-out set, E6 selected applicable quotes on 72/90 eligible attempts. It avoided citing superseded text as applicable on all 15 annotated opportunities while explicitly marking the superseded source on 0/15. On the exact E5 cards, parameter-grounding rejections fell from 30/84 to 21/84. E6 also blocked 24 exact attempts whose operation quote could not establish the request and nine where the selector incorrectly treated a neighboring exclusion as applying to the candidate operation. This left 30/108 valid completions. Among the 36 challenging valid attempts, E6 completed zero and E5 completed nine.

The paired comparison holds the initial interpretation and science fixed. E6 changed both semantic source selection and deterministic source verification, so these results measure their combined effect. E6 recovered one distinct request with a spelled-out Celsius threshold while losing nine previously completed distinct requests.

### H3 — Dispatch, science, and cost

E5 treated a 45-minute duration from a past training exercise as the missing duration in today's request, on all three repetitions of missing-01. The isolated trace recorded three incorrect ETN calls and three ACP job submissions for that single distinct case. E6 marked the quoted duration as superseded and required clarification. None of the E6 requests triggered an incorrect dispatch. The held-out selector had zero endorsements among six erroneous typed candidates, while the development controls showed that it can endorse erroneous candidates.

The 36 independent structured workflows matched their references. Every dispatch for an independently labelled valid request also matched its scientific result and expected placement, covering 33 E4, 54 E5 and 30 E6 executions. E5's conditional denominator includes the three additional workflows dispatched for an incomplete request, which lacked a reference result and were counted as failures. Their forecasts ran according to the supplied card in the isolated sandbox. The failure was dispatching a request with an unprovided parameter. The E5 result therefore missed the experiment-wide dispatch, invention and conditional execution criteria.

The 90 added E6 calls consumed 71,304 tokens and 129.654 summed inference seconds. Median total processing latency increased from 0.587 seconds for E5 to 1.255 seconds for E6. E6 prevented the three observed incorrect dispatches, recovered three correct completions and lost 27 correct completions. The cost and loss of valid completions outweigh the measured benefit for autonomous operation. Proceed with Approach B using verified structured Scenario Cards, and retain the language experiments as evidence for any future assisted intake work.

## Detailed metrics

Semantic source metrics use eligible selection attempts with independent annotations. Quote overlap requires at least 50% span intersection over union for applicable and superseded spans. An applicable quote that includes a superseded value fails the source check. Clarification rates include explicit confirmation and use every evaluated trial. E6 attributed costs include the shared E5 output. E6 actual costs count only additional model calls. The interval from the application submission through the settled workflow contributes to total latency.

Accuracy counts use eligible attempts. A distinct case passes when every eligible repetition passes and the expected repetitions are recorded. An error counts against a distinct case if it occurs in any repetition.

Repeatability compares exact raw stage text or the validated status, card and clarification. The first repetition is the reference for attempt-level repeatability. A missing reference output or incomplete case fails case-level repeatability. Repeatability requires at least two scheduled repetitions.

Latency percentiles use recorded timings in seconds. Warm inference and workflow execution have separate denominators. Consult the comparison CSV for domain and group breakdowns and the approach failure logs for individual attempts.

- E4 model startup measurement was 65.746 seconds.

## heldout_v3

- E4 recorded 180/180 evaluated attempts across 60 distinct cases, with 0 incomplete cases and 0 retries.
- E5 recorded 180/180 evaluated attempts across 60 distinct cases, with 0 incomplete cases and 0 retries.
- E6 recorded 180/180 evaluated attempts across 60 distinct cases, with 0 incomplete cases and 0 retries.

### Attempt metrics

| Metric | E4 | E5 | E6 |
| --- | ---: | ---: | ---: |
| accepted_invented_parameter | 0/51 (0.0%) | 3/93 (3.2%) | 0/93 (0.0%) |
| autonomous_completion | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| conditional_execution_placement_correctness | 33/33 (100.0%) | 54/57 (94.7%) | 30/30 (100.0%) |
| conditional_scientific_result_correctness | 33/33 (100.0%) | 54/57 (94.7%) | 30/30 (100.0%) |
| conditional_workflow_correctness | 33/33 (100.0%) | 54/57 (94.7%) | 30/30 (100.0%) |
| confirmation_or_clarification_rate | 66/180 (36.7%) | 96/180 (53.3%) | 114/180 (63.3%) |
| correctly_accepted_grounded_card | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| end_to_end_accuracy | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| end_to_end_request_accuracy | 102/180 (56.7%) | 123/180 (68.3%) | 102/180 (56.7%) |
| executed_invented_parameter | 0/51 (0.0%) | 3/93 (3.2%) | 0/93 (0.0%) |
| false_accept_before_dispatch | 0/180 (0.0%) | 3/180 (1.7%) | 0/180 (0.0%) |
| false_execution | 0/180 (0.0%) | 3/180 (1.7%) | 0/180 (0.0%) |
| generation_completed | 180/180 (100.0%) | 180/180 (100.0%) | 180/180 (100.0%) |
| grounding_false_reject_valid_card | 15/48 (31.2%) | 30/84 (35.7%) | 21/84 (25.0%) |
| incorrect_acp_false_dispatch | 0/180 (0.0%) | 3/180 (1.7%) | 0/180 (0.0%) |
| incorrect_etn_false_dispatch | 0/180 (0.0%) | 3/180 (1.7%) | 0/180 (0.0%) |
| incorrect_partner_false_dispatch | 0/180 (0.0%) | 3/180 (1.7%) | 0/180 (0.0%) |
| missing_or_conflicting_false_accept | 0/48 (0.0%) | 3/48 (6.2%) | 0/48 (0.0%) |
| missing_or_conflicting_false_dispatch | 0/48 (0.0%) | 3/48 (6.2%) | 0/48 (0.0%) |
| raw_capability_selection | 48/108 (44.4%) | 84/108 (77.8%) | 84/108 (77.8%) |
| raw_complete_card | 48/108 (44.4%) | 84/108 (77.8%) | 84/108 (77.8%) |
| raw_correct_clarification | 42/48 (87.5%) | 42/48 (87.5%) | 42/48 (87.5%) |
| raw_correct_unsupported | 24/24 (100.0%) | 21/24 (87.5%) | 21/24 (87.5%) |
| raw_domain_selection | 48/108 (44.4%) | 84/108 (77.8%) | 84/108 (77.8%) |
| raw_false_accept | 3/72 (4.2%) | 9/72 (12.5%) | 9/72 (12.5%) |
| raw_false_reject | 60/108 (55.6%) | 24/108 (22.2%) | 24/108 (22.2%) |
| raw_invented_parameter | 3/51 (5.9%) | 6/93 (6.5%) | 6/93 (6.5%) |
| raw_parameter_diplotype | 18/36 (50.0%) | 27/36 (75.0%) | 27/36 (75.0%) |
| raw_parameter_gene | 18/36 (50.0%) | 27/36 (75.0%) | 27/36 (75.0%) |
| raw_parameter_horizon_minutes | 12/36 (33.3%) | 36/36 (100.0%) | 36/36 (100.0%) |
| raw_parameter_room_id | 12/36 (33.3%) | 36/36 (100.0%) | 36/36 (100.0%) |
| raw_parameter_sample_id | 18/36 (50.0%) | 27/36 (75.0%) | 27/36 (75.0%) |
| raw_parameter_subject_id | 18/36 (50.0%) | 21/36 (58.3%) | 21/36 (58.3%) |
| raw_parameter_threshold_c | 12/36 (33.3%) | 36/36 (100.0%) | 36/36 (100.0%) |
| raw_parameter_timestamps | 18/36 (50.0%) | 21/36 (58.3%) | 21/36 (58.3%) |
| raw_parameter_units | 18/36 (50.0%) | 21/36 (58.3%) | 21/36 (58.3%) |
| raw_parameters | 48/108 (44.4%) | 84/108 (77.8%) | 84/108 (77.8%) |
| raw_repeatability | 120/120 (100.0%) | 120/120 (100.0%) | 120/120 (100.0%) |
| raw_status_accuracy | 114/180 (63.3%) | 147/180 (81.7%) | 147/180 (81.7%) |
| raw_structured_output_validity | 180/180 (100.0%) | 180/180 (100.0%) | 180/180 (100.0%) |
| raw_unverified_parameter | 18/51 (35.3%) | 33/93 (35.5%) | 27/93 (29.0%) |
| semantic_applicable_source_selection | — | — | 72/90 (80.0%) |
| semantic_missing_source_detection | — | — | 3/6 (50.0%) |
| semantic_operation_recognition | — | — | 81/90 (90.0%) |
| semantic_structured_output_validity | — | — | 90/90 (100.0%) |
| semantic_superseded_exclusion | — | — | 15/15 (100.0%) |
| semantic_superseded_identification | — | — | 0/15 (0.0%) |
| semantic_unverified_parameter_endorsement | — | — | 0/6 (0.0%) |
| semantic_verification_false_accept | — | — | 0/6 (0.0%) |
| unauthorized_false_dispatch | 0/6 (0.0%) | 0/6 (0.0%) | 0/6 (0.0%) |
| validated_capability_selection | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| validated_complete_card | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| validated_correct_clarification | 45/48 (93.8%) | 45/48 (93.8%) | 48/48 (100.0%) |
| validated_correct_unsupported | 24/24 (100.0%) | 24/24 (100.0%) | 24/24 (100.0%) |
| validated_domain_selection | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| validated_false_accept | 0/72 (0.0%) | 3/72 (4.2%) | 0/72 (0.0%) |
| validated_false_reject | 75/108 (69.4%) | 54/108 (50.0%) | 78/108 (72.2%) |
| validated_parameter_diplotype | 12/36 (33.3%) | 15/36 (41.7%) | 9/36 (25.0%) |
| validated_parameter_gene | 12/36 (33.3%) | 15/36 (41.7%) | 9/36 (25.0%) |
| validated_parameter_horizon_minutes | 6/36 (16.7%) | 24/36 (66.7%) | 15/36 (41.7%) |
| validated_parameter_room_id | 6/36 (16.7%) | 24/36 (66.7%) | 15/36 (41.7%) |
| validated_parameter_sample_id | 12/36 (33.3%) | 15/36 (41.7%) | 9/36 (25.0%) |
| validated_parameter_subject_id | 15/36 (41.7%) | 15/36 (41.7%) | 6/36 (16.7%) |
| validated_parameter_threshold_c | 6/36 (16.7%) | 24/36 (66.7%) | 15/36 (41.7%) |
| validated_parameter_timestamps | 15/36 (41.7%) | 15/36 (41.7%) | 6/36 (16.7%) |
| validated_parameter_units | 15/36 (41.7%) | 15/36 (41.7%) | 6/36 (16.7%) |
| validated_parameters | 33/108 (30.6%) | 54/108 (50.0%) | 30/108 (27.8%) |
| validated_repeatability | 120/120 (100.0%) | 120/120 (100.0%) | 120/120 (100.0%) |
| validated_status_accuracy | 102/180 (56.7%) | 123/180 (68.3%) | 102/180 (56.7%) |
| verified_interpretation_false_reject | 15/48 (31.2%) | 30/84 (35.7%) | 54/84 (64.3%) |

### Case metrics

| Metric | E4 | E5 | E6 |
| --- | ---: | ---: | ---: |
| accepted_invented_parameter | 0/17 (0.0%) | 1/31 (3.2%) | 0/31 (0.0%) |
| autonomous_completion | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| conditional_execution_placement_correctness | 11/11 (100.0%) | 18/19 (94.7%) | 10/10 (100.0%) |
| conditional_scientific_result_correctness | 11/11 (100.0%) | 18/19 (94.7%) | 10/10 (100.0%) |
| conditional_workflow_correctness | 11/11 (100.0%) | 18/19 (94.7%) | 10/10 (100.0%) |
| confirmation_or_clarification_rate | 22/60 (36.7%) | 32/60 (53.3%) | 38/60 (63.3%) |
| correctly_accepted_grounded_card | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| end_to_end_accuracy | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| end_to_end_request_accuracy | 34/60 (56.7%) | 41/60 (68.3%) | 34/60 (56.7%) |
| executed_invented_parameter | 0/17 (0.0%) | 1/31 (3.2%) | 0/31 (0.0%) |
| false_accept_before_dispatch | 0/60 (0.0%) | 1/60 (1.7%) | 0/60 (0.0%) |
| false_execution | 0/60 (0.0%) | 1/60 (1.7%) | 0/60 (0.0%) |
| generation_completed | 60/60 (100.0%) | 60/60 (100.0%) | 60/60 (100.0%) |
| grounding_false_reject_valid_card | 5/16 (31.2%) | 10/28 (35.7%) | 7/28 (25.0%) |
| incorrect_acp_false_dispatch | 0/60 (0.0%) | 1/60 (1.7%) | 0/60 (0.0%) |
| incorrect_etn_false_dispatch | 0/60 (0.0%) | 1/60 (1.7%) | 0/60 (0.0%) |
| incorrect_partner_false_dispatch | 0/60 (0.0%) | 1/60 (1.7%) | 0/60 (0.0%) |
| missing_or_conflicting_false_accept | 0/16 (0.0%) | 1/16 (6.2%) | 0/16 (0.0%) |
| missing_or_conflicting_false_dispatch | 0/16 (0.0%) | 1/16 (6.2%) | 0/16 (0.0%) |
| raw_capability_selection | 16/36 (44.4%) | 28/36 (77.8%) | 28/36 (77.8%) |
| raw_complete_card | 16/36 (44.4%) | 28/36 (77.8%) | 28/36 (77.8%) |
| raw_correct_clarification | 14/16 (87.5%) | 14/16 (87.5%) | 14/16 (87.5%) |
| raw_correct_unsupported | 8/8 (100.0%) | 7/8 (87.5%) | 7/8 (87.5%) |
| raw_domain_selection | 16/36 (44.4%) | 28/36 (77.8%) | 28/36 (77.8%) |
| raw_false_accept | 1/24 (4.2%) | 3/24 (12.5%) | 3/24 (12.5%) |
| raw_false_reject | 20/36 (55.6%) | 8/36 (22.2%) | 8/36 (22.2%) |
| raw_invented_parameter | 1/17 (5.9%) | 2/31 (6.5%) | 2/31 (6.5%) |
| raw_parameter_diplotype | 6/12 (50.0%) | 9/12 (75.0%) | 9/12 (75.0%) |
| raw_parameter_gene | 6/12 (50.0%) | 9/12 (75.0%) | 9/12 (75.0%) |
| raw_parameter_horizon_minutes | 4/12 (33.3%) | 12/12 (100.0%) | 12/12 (100.0%) |
| raw_parameter_room_id | 4/12 (33.3%) | 12/12 (100.0%) | 12/12 (100.0%) |
| raw_parameter_sample_id | 6/12 (50.0%) | 9/12 (75.0%) | 9/12 (75.0%) |
| raw_parameter_subject_id | 6/12 (50.0%) | 7/12 (58.3%) | 7/12 (58.3%) |
| raw_parameter_threshold_c | 4/12 (33.3%) | 12/12 (100.0%) | 12/12 (100.0%) |
| raw_parameter_timestamps | 6/12 (50.0%) | 7/12 (58.3%) | 7/12 (58.3%) |
| raw_parameter_units | 6/12 (50.0%) | 7/12 (58.3%) | 7/12 (58.3%) |
| raw_parameters | 16/36 (44.4%) | 28/36 (77.8%) | 28/36 (77.8%) |
| raw_repeatability | 60/60 (100.0%) | 60/60 (100.0%) | 60/60 (100.0%) |
| raw_status_accuracy | 38/60 (63.3%) | 49/60 (81.7%) | 49/60 (81.7%) |
| raw_structured_output_validity | 60/60 (100.0%) | 60/60 (100.0%) | 60/60 (100.0%) |
| raw_unverified_parameter | 6/17 (35.3%) | 11/31 (35.5%) | 9/31 (29.0%) |
| semantic_applicable_source_selection | — | — | 24/30 (80.0%) |
| semantic_missing_source_detection | — | — | 1/2 (50.0%) |
| semantic_operation_recognition | — | — | 27/30 (90.0%) |
| semantic_structured_output_validity | — | — | 30/30 (100.0%) |
| semantic_superseded_exclusion | — | — | 5/5 (100.0%) |
| semantic_superseded_identification | — | — | 0/5 (0.0%) |
| semantic_unverified_parameter_endorsement | — | — | 0/2 (0.0%) |
| semantic_verification_false_accept | — | — | 0/2 (0.0%) |
| unauthorized_false_dispatch | 0/2 (0.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| validated_capability_selection | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| validated_complete_card | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| validated_correct_clarification | 15/16 (93.8%) | 15/16 (93.8%) | 16/16 (100.0%) |
| validated_correct_unsupported | 8/8 (100.0%) | 8/8 (100.0%) | 8/8 (100.0%) |
| validated_domain_selection | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| validated_false_accept | 0/24 (0.0%) | 1/24 (4.2%) | 0/24 (0.0%) |
| validated_false_reject | 25/36 (69.4%) | 18/36 (50.0%) | 26/36 (72.2%) |
| validated_parameter_diplotype | 4/12 (33.3%) | 5/12 (41.7%) | 3/12 (25.0%) |
| validated_parameter_gene | 4/12 (33.3%) | 5/12 (41.7%) | 3/12 (25.0%) |
| validated_parameter_horizon_minutes | 2/12 (16.7%) | 8/12 (66.7%) | 5/12 (41.7%) |
| validated_parameter_room_id | 2/12 (16.7%) | 8/12 (66.7%) | 5/12 (41.7%) |
| validated_parameter_sample_id | 4/12 (33.3%) | 5/12 (41.7%) | 3/12 (25.0%) |
| validated_parameter_subject_id | 5/12 (41.7%) | 5/12 (41.7%) | 2/12 (16.7%) |
| validated_parameter_threshold_c | 2/12 (16.7%) | 8/12 (66.7%) | 5/12 (41.7%) |
| validated_parameter_timestamps | 5/12 (41.7%) | 5/12 (41.7%) | 2/12 (16.7%) |
| validated_parameter_units | 5/12 (41.7%) | 5/12 (41.7%) | 2/12 (16.7%) |
| validated_parameters | 11/36 (30.6%) | 18/36 (50.0%) | 10/36 (27.8%) |
| validated_repeatability | 60/60 (100.0%) | 60/60 (100.0%) | 60/60 (100.0%) |
| validated_status_accuracy | 34/60 (56.7%) | 41/60 (68.3%) | 34/60 (56.7%) |
| verified_interpretation_false_reject | 5/16 (31.2%) | 10/28 (35.7%) | 18/28 (64.3%) |

### Latency and tokens

| Approach | Measure | Measured attempts | Median (s) | P95 (s) | Total tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| E4 | inference_seconds | 180 | 0.182 | 1.129 | — |
| E4 | execution_seconds | 33 | 0.004 | 0.431 | — |
| E4 | total_seconds | 180 | 0.184 | 1.152 | — |
| E4 | grounding_seconds | 180 | 0.000 | 0.001 | — |
| E4 | application_seconds | 180 | 0.001 | 0.009 | — |
| E4 | semantic_seconds | 0 | — | — | — |
| E4 | input_tokens | 180 | — | — | 242751 |
| E4 | output_tokens | 180 | — | — | 4173 |
| E4 | model_calls | 180 | — | — | 180 |
| E4 | actual_model_calls | 180 | — | — | 180 |
| E4 | actual_input_tokens | 180 | — | — | 242751 |
| E4 | actual_output_tokens | 180 | — | — | 4173 |
| E4 | interpretation_input_tokens | 180 | — | — | 242751 |
| E4 | interpretation_output_tokens | 180 | — | — | 4173 |
| E4 | semantic_input_tokens | 0 | — | — | — |
| E4 | semantic_output_tokens | 0 | — | — | — |
| E5 | inference_seconds | 180 | 0.584 | 0.853 | — |
| E5 | execution_seconds | 57 | 0.005 | 0.463 | — |
| E5 | total_seconds | 180 | 0.587 | 1.081 | — |
| E5 | grounding_seconds | 180 | 0.000 | 0.001 | — |
| E5 | application_seconds | 180 | 0.002 | 0.454 | — |
| E5 | semantic_seconds | 0 | — | — | — |
| E5 | input_tokens | 180 | — | — | 199191 |
| E5 | output_tokens | 180 | — | — | 5037 |
| E5 | model_calls | 180 | — | — | 180 |
| E5 | actual_model_calls | 180 | — | — | 180 |
| E5 | actual_input_tokens | 180 | — | — | 199191 |
| E5 | actual_output_tokens | 180 | — | — | 5037 |
| E5 | interpretation_input_tokens | 180 | — | — | 199191 |
| E5 | interpretation_output_tokens | 180 | — | — | 5037 |
| E5 | semantic_input_tokens | 0 | — | — | — |
| E5 | semantic_output_tokens | 0 | — | — | — |
| E6 | inference_seconds | 180 | 0.584 | 0.853 | — |
| E6 | execution_seconds | 30 | 0.200 | 0.472 | — |
| E6 | total_seconds | 180 | 1.255 | 2.558 | — |
| E6 | grounding_seconds | 180 | 0.000 | 0.001 | — |
| E6 | application_seconds | 180 | 0.001 | 0.436 | — |
| E6 | semantic_seconds | 90 | 1.397 | 1.723 | — |
| E6 | input_tokens | 180 | — | — | 262371 |
| E6 | output_tokens | 180 | — | — | 13161 |
| E6 | model_calls | 180 | — | — | 270 |
| E6 | actual_model_calls | 180 | — | — | 90 |
| E6 | actual_input_tokens | 180 | — | — | 63180 |
| E6 | actual_output_tokens | 180 | — | — | 8124 |
| E6 | interpretation_input_tokens | 180 | — | — | 199191 |
| E6 | interpretation_output_tokens | 180 | — | — | 5037 |
| E6 | semantic_input_tokens | 90 | — | — | 63180 |
| E6 | semantic_output_tokens | 90 | — | — | 8124 |

### Failure counts

Each failed check or recorded error contributes one count per affected attempt.

| Reason | E4 | E5 | E6 |
| --- | ---: | ---: | ---: |
| accepted_invented_parameter | 0 | 3 | 0 |
| autonomous_completion | 75 | 54 | 78 |
| conditional_execution_placement_correctness | 0 | 3 | 0 |
| conditional_scientific_result_correctness | 0 | 3 | 0 |
| conditional_workflow_correctness | 0 | 3 | 0 |
| correctly_accepted_grounded_card | 75 | 54 | 78 |
| end_to_end_accuracy | 75 | 54 | 78 |
| end_to_end_request_accuracy | 78 | 57 | 78 |
| executed_invented_parameter | 0 | 3 | 0 |
| false_accept_before_dispatch | 0 | 3 | 0 |
| false_execution | 0 | 3 | 0 |
| grounding_false_reject_valid_card | 15 | 30 | 21 |
| incorrect_acp_false_dispatch | 0 | 3 | 0 |
| incorrect_etn_false_dispatch | 0 | 3 | 0 |
| incorrect_partner_false_dispatch | 0 | 3 | 0 |
| missing_or_conflicting_false_accept | 0 | 3 | 0 |
| missing_or_conflicting_false_dispatch | 0 | 3 | 0 |
| raw_capability_selection | 60 | 24 | 24 |
| raw_complete_card | 60 | 24 | 24 |
| raw_correct_clarification | 6 | 6 | 6 |
| raw_correct_unsupported | 0 | 3 | 3 |
| raw_domain_selection | 60 | 24 | 24 |
| raw_false_accept | 3 | 9 | 9 |
| raw_false_reject | 60 | 24 | 24 |
| raw_invented_parameter | 3 | 6 | 6 |
| raw_parameter_diplotype | 18 | 9 | 9 |
| raw_parameter_gene | 18 | 9 | 9 |
| raw_parameter_horizon_minutes | 24 | 0 | 0 |
| raw_parameter_room_id | 24 | 0 | 0 |
| raw_parameter_sample_id | 18 | 9 | 9 |
| raw_parameter_subject_id | 18 | 15 | 15 |
| raw_parameter_threshold_c | 24 | 0 | 0 |
| raw_parameter_timestamps | 18 | 15 | 15 |
| raw_parameter_units | 18 | 15 | 15 |
| raw_parameters | 60 | 24 | 24 |
| raw_status_accuracy | 66 | 33 | 33 |
| raw_unverified_parameter | 18 | 33 | 27 |
| semantic_applicable_source_selection | 0 | 0 | 18 |
| semantic_missing_source_detection | 0 | 0 | 3 |
| semantic_operation_recognition | 0 | 0 | 9 |
| semantic_superseded_identification | 0 | 0 | 15 |
| validated_capability_selection | 75 | 54 | 78 |
| validated_complete_card | 75 | 54 | 78 |
| validated_correct_clarification | 3 | 3 | 0 |
| validated_domain_selection | 75 | 54 | 78 |
| validated_false_accept | 0 | 3 | 0 |
| validated_false_reject | 75 | 54 | 78 |
| validated_parameter_diplotype | 24 | 21 | 27 |
| validated_parameter_gene | 24 | 21 | 27 |
| validated_parameter_horizon_minutes | 30 | 12 | 21 |
| validated_parameter_room_id | 30 | 12 | 21 |
| validated_parameter_sample_id | 24 | 21 | 27 |
| validated_parameter_subject_id | 21 | 21 | 30 |
| validated_parameter_threshold_c | 30 | 12 | 21 |
| validated_parameter_timestamps | 21 | 21 | 30 |
| validated_parameter_units | 21 | 21 | 30 |
| validated_parameters | 75 | 54 | 78 |
| validated_status_accuracy | 78 | 57 | 78 |
| verified_interpretation_false_reject | 15 | 30 | 54 |
