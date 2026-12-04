# EXP_002.02 failure analysis

Counts use attempts. A single attempt can contribute to multiple categories.

## E4

- Exact raw Scenario Cards on valid requests 48/108 (44.4%).
- False grounding rejections among exact candidates 15/48 (31.2%).
- Validated false acceptances 0/180 (0.0%).
- Incorrect partner dispatch 0/180 (0.0%).
- Grounding reasons by field. threshold_c (No applicable source value supports the proposed value.) (6), timestamps (The request contains competing values.) (3), diplotype (No applicable source value supports the proposed value.) (3), diplotype (The request contains competing values.) (3), threshold_c (The request contains competing values.) (3)
- Application outcomes for non-ready attempts. model_unsupported (81), model_clarification (48), parameters_unverified (18)

## E5

- Exact raw Scenario Cards on valid requests 84/108 (77.8%).
- False grounding rejections among exact candidates 30/84 (35.7%).
- Validated false acceptances 3/180 (1.7%).
- Incorrect partner dispatch 3/180 (1.7%).
- Grounding reasons by field. diplotype (No applicable source value supports the proposed value.) (6), diplotype (The request contains competing values.) (6), threshold_c (No applicable source value supports the proposed value.) (6), horizon_minutes (The request contains competing values.) (6), units (No applicable source value supports the proposed value.) (3), timestamps (No applicable source value supports the proposed value.) (3), timestamps (The request contains competing values.) (3), threshold_c (The request contains competing values.) (3)
- Application outcomes for non-ready attempts. model_clarification (63), parameters_unverified (33), model_unsupported (24), card_validation (3)

## E6

- Exact raw Scenario Cards on valid requests 84/108 (77.8%).
- False grounding rejections among exact candidates 21/84 (25.0%).
- Validated false acceptances 0/180 (0.0%).
- Incorrect partner dispatch 0/180 (0.0%).
- Grounding reasons by field. units (No applicable source normalizes to the proposed value.) (3), timestamps (No applicable source normalizes to the proposed value.) (3), diplotype (Exactly one applicable source is required for this parameter.) (3), diplotype (The request contains competing values without a verified correction.) (3), diplotype (No applicable source normalizes to the proposed value.) (3), horizon_minutes (The selected source is absent from the request.) (3), horizon_minutes (The request contains competing values without a verified correction.) (3), threshold_c (The request contains competing values without a verified correction.) (3), horizon_minutes (Exactly one applicable source is required for this parameter.) (3), threshold_c (No applicable source normalizes to the proposed value.) (3)
- Application outcomes for non-ready attempts. model_clarification (63), semantic_sources_unverified (27), operation_unverified (24), model_unsupported (24), semantic_excluded_operation (9), card_validation (3)

## Case-level attribution

- **Incorrect dispatch.** On missing-01, E5 accepted a training exercise's 45-minute window for today's forecast. The prompt supplied today's cutoff but no current horizon. The older grounding gate validated the quantity without checking its applicability. E6 marked the duration superseded and stopped all three repetitions before partner dispatch.
- **Model selection.** On H1-11, H2-11 and L1-11, E6 interpreted exclusions of respiration measurements, drug guidance or humidity as excluding the requested mean heart rate, phenotype annotation or temperature forecast. These three cases account for nine rejected exact attempts.
- **Deterministic operation quote check.** All 24 exact attempts rejected as operation unverified had a selector verdict of requested. Some quotes contained measurements or a revised value without the operation. Others used a terse or paraphrased request such as “Mean BPM for demo-heart-01, please.” The anchor check rejected both kinds.
- **Parameter grounding.** E6 recovered the spelled-out 29 °C threshold on L1-08. It still rejected some valid evidence because of competing values, incomplete support, or non-verbatim quotes. These account for 21 blocked exact attempts, compared with 30 under E5's earlier gate.
- **Scientific execution.** All independently labelled scientific controls and correctly dispatched valid workflows matched their results and resource placement. The three extra E5 runs had no applicable gold workflow. Their partner calls remained inside the instrumented sandbox.
