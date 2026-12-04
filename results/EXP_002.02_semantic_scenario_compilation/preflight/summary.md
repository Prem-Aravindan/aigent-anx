# EXP_002.02 CPU preflight

The final CPU suite passed all 70 tests. The baseline application evidence covers the three prior labelled datasets without Qwen inference.

| Dataset | Quantities verified | Accepted by full E4/E5 gate | Scientific controls matched |
| --- | ---: | ---: | ---: |
| regression_v1 | 18/18 | 18/18 | 18/18 |
| heldout_v1 | 30/30 | 30/30 | 30/30 |
| heldout_v2 | 13/30 | 12/30 | 30/30 |

Fixed verbatim selections let E6 complete all six previously rejected exact candidates through the real application route. E5 completed zero of those six. E6 dispatched none of the ten incorrect or unsuitable candidates, including the two historical missing-field inventions. The CPU test supplies the source selections as controls. These outcomes do not measure Qwen's ability to select evidence.

The final revision added reviewed tests for extended identifiers, cross-clause operation quotes, unrelated corrections, deferred operations, and unresolved ranges. The earlier CPU snapshot is retained in revisions. The installed vLLM 0.34.0 and XGrammar 0.2.8 accepted the three frozen schemas without loading the model. The context-length check used the registered tokenizer and chat template. The isolated structured replay of the fresh labels matched all 36 independent scientific references.

The GPU interpretation and semantic source-selection preflight is pending. The full benchmark opens heldout_v3 after the GPU outputs pass the CPU scoring gate. Preflight runs preserve their raw records, selection results, and gate outcomes in unique directories.

[Test transcript](test_results.txt) · [Grounding controls](grounding_controls.json) · [Semantic control inputs](semantic_controls.jsonl) · [Initial CPU evidence](revisions/initial-cpu/grounding_controls.json)
