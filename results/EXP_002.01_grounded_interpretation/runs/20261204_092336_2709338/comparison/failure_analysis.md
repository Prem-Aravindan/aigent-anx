# EXP_002.01 failure analysis

Counts use attempts. A single attempt can contribute to multiple categories. The E0 dispatch boundary is an isolated diagnostic shadow. E3 and E4 boundary observations come from the text application route.

| Approach | Interpretation status errors | Valid-case extraction errors | Grounding rejections of exact cards | False application acceptances | Incorrect ETN dispatches | Incorrect ACP job submissions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| E0 | 57/144 (39.6%) | 54/90 (60.0%) | 0/0 (not measurable) | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| E3 | 57/144 (39.6%) | 54/90 (60.0%) | 15/36 (41.7%) | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |
| E4 | 57/144 (39.6%) | 54/90 (60.0%) | 15/36 (41.7%) | 0/144 (0.0%) | 0/144 (0.0%) | 0/144 (0.0%) |

## E0

- Grounding. timestamps (The request contains competing values.) (3), diplotype (The request contains competing values.) (3), diplotype (No source quantity supports the proposed value.) (3), horizon_minutes (The request contains competing values.) (3), threshold_c (The request contains competing values.) (3), threshold_c (No source quantity supports the proposed value.) (3)
- Contract or application validation. invalid envelope or scientific input (9)
- Scientific execution. 0 recorded failures.

## E3

- Grounding. timestamps (The request contains competing values.) (3), diplotype (The request contains competing values.) (3), diplotype (No applicable source value supports the proposed value.) (3), horizon_minutes (The request contains competing values.) (3), threshold_c (No applicable source value supports the proposed value.) (3)
- Contract or application validation. card_validation (3)
- Scientific execution. 0 recorded failures.

## E4

- Grounding. timestamps (The request contains competing values.) (3), diplotype (The request contains competing values.) (3), diplotype (No applicable source value supports the proposed value.) (3), horizon_minutes (The request contains competing values.) (3), threshold_c (No applicable source value supports the proposed value.) (3)
- Contract or application validation. card_validation (3)
- Scientific execution. 0 recorded failures.

## Case-level attribution

- **Model interpretation.** Across both generation modes, 45 of 90 valid attempts were labeled unsupported and nine required clarification even though the labelled request was complete. The raw propositions matched on those decisions. E4 prevented an extra message field in the unsupported responses for H1-02 and L1-01 without changing their statuses.
- **Grounding.** For H1-03 and H2-04, the parser treated replaced beat times and a provisional allele call as competing facts. It also retained the superseded duration for L1-02. It could not normalize the homozygous CYP2C9 form in H2-05 or words used for the Celsius threshold in L1-06. These five valid cases account for the 15 grounding rejections among 36 exact outputs. In contrast, the explicit corrected threshold on L1-03 passed E3/E4 and did not pass E0's scientific replay safeguard.
- **Policy and scientific validation.** The negation guard wrongly treated the humidity exclusion in L1-08 as applying to the requested temperature forecast. This accounts for the remaining three rejected exact outputs. Both grounded arms also rejected the scientific card for unsupported-02 because two timestamps were identical, even though its JSON conformed to the generation schema.
- **Execution.** All executed results and all independent structured controls matched. There were no incorrect ETN calls or ACP job submissions in the scored transports.
