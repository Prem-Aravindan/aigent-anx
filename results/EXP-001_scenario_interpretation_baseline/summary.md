# Experiment 01 scenario interpretation baseline

The original Qwen3.5-4B single-pass interpreter completed 90 interpretations across 30 prompts in Slurm job 2707338. Three structured workflows matched their independent references. Qwen produced the exact card in 39 of 54 complete attempts, handled 6 of 12 missing-information and 12 of 12 ambiguous attempts correctly, and rejected all 12 unsupported attempts correctly. It guessed a 15-minute horizon in three attempts on one incomplete prompt. The scorer recorded those decisions and withheld the proposals from execution. The 39 executed proposals matched the scientific references and placement.

The raw output, scored report and Slurm log are byte-for-byte copies of the original workspace artifacts. The manifest records provenance and checksums. Experiment 02 adds a label-blind ANX dispatch audit.

[Manifest](manifest.json) · [Raw output](raw/raw-2707338.jsonl) · [Metrics](metrics/report-2707338.json) · [Slurm log](logs/qwen-2707338.log)
