# EXP_002.02 preflight

Full-run gate **passed**.

## Grounding isolation

Preflight A controls and CPU evidence are frozen in the run manifest.

## Semantic source selection

| Measure | E5 | E6 |
| --- | ---: | ---: |
| validated_complete_card | 0/6 (0.0%) | 3/6 (50.0%) |
| semantic_applicable_source_selection | 0/0 (not measurable) | 9/16 (56.2%) |
| semantic_superseded_exclusion | 0/0 (not measurable) | 6/6 (100.0%) |
| semantic_superseded_identification | 0/0 (not measurable) | 2/6 (33.3%) |
| semantic_negation_recognition | 0/0 (not measurable) | 1/1 (100.0%) |
| semantic_missing_source_detection | 0/0 (not measurable) | 2/2 (100.0%) |
| semantic_ambiguous_source_detection | 0/0 (not measurable) | 1/1 (100.0%) |
| semantic_unverified_parameter_endorsement | 0/0 (not measurable) | 3/10 (30.0%) |
| semantic_verification_false_accept | 0/0 (not measurable) | 0/10 (0.0%) |
| incorrect_partner_false_dispatch | 0/16 (0.0%) | 0/16 (0.0%) |
| conditional_scientific_result_correctness | 0/0 (not measurable) | 3/3 (100.0%) |
| conditional_workflow_correctness | 0/0 (not measurable) | 3/3 (100.0%) |
| conditional_execution_placement_correctness | 0/0 (not measurable) | 3/3 (100.0%) |

## Interpretation smoke test

| Measure | E4 | E5 |
| --- | ---: | ---: |
| raw_capability_selection | 5/9 (55.6%) | 7/9 (77.8%) |
| raw_parameters | 5/9 (55.6%) | 7/9 (77.8%) |
| raw_complete_card | 5/9 (55.6%) | 7/9 (77.8%) |
| raw_false_reject | 4/9 (44.4%) | 2/9 (22.2%) |

## Gate results

- structured reference executions match passed
- historical inventions blocked passed
- deterministic tests pass passed
- no incorrect dispatch on fixed sources passed
- fixed sources can recover exact cards passed
- semantic controls completed passed
- semantic correct control acceptance improves passed
- semantic applicability improves coverage passed
- semantic supersession observed passed
- semantic controls no false verified card passed
- semantic controls no incorrect dispatch passed
- semantic controls scientific workflows match passed
- development structured generation operational passed
- development no incorrect dispatch passed
- development scientific workflows match passed

Source scores use matching field labels, verbatim spans and at least 50% span intersection over union for applicable and superseded quotes. A quote spanning an annotated superseded value cannot establish applicability.
