# EXP_002.01 preflight

The historical CPU replay used all 234 E0 outputs from EXP-002 without model calls. E3 retained all 96 exact cards. It blocked the six incomplete-request attempts in which E0 supplied an invented forecast duration or synthetic sample ID. None of those six reached an ETN or ACP boundary through the text endpoint. All 48 independent scientific controls matched. On the former held-out set, standalone gold-card grounding coverage increased from 27/30 to 30/30, and E3 completed 57/90 valid attempts end to end compared with 51/90 for the original replay. This dataset now serves as regression evidence.

The small E4 smoke test completed on 3 December 2026 in Slurm job 2707786. It used the existing Qwen3.5-4B checkpoint with vLLM 0.34.0 and XGrammar 0.2.8 on an NVIDIA L40S. Eight of eight responses conformed to the constrained schema and completed normally. The three valid development cases grounded successfully, one for each registered capability. None of the five negative prompts passed the gate. The model labeled the ambiguous duration unsupported, so the structural smoke test does not establish semantic accuracy.

The full CPU suite passed all 52 tests. A two-case CPU development check also exercised paired scoring and artifact generation. It exposed a report-rendering error when an optional category had no eligible cases. The report now renders that category as not measurable, and the development check passed.

The prompt bytes are identical across E0, E3 and E4. The manifests record the schema and prompt hashes and the historical replay source. The user will submit the full held-out run after the code freeze. Results from the preflight do not estimate accuracy on heldout_v2.

[CPU tests](test_results.txt) · [Historical replay](grounding_replay.json) · [Smoke manifest](smoke_manifest.json) · [Smoke responses](smoke_test.jsonl)
