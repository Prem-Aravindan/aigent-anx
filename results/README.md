# AIGENT ANX experimental results

[Experiment index](experiment_index.csv)

- [Experiment 01 baseline](EXP-001_scenario_interpretation_baseline/summary.md) contains the original run artifacts and an archival provenance manifest.
- [Experiment 02 interpretation optimization](EXP-002_interpretation_optimization/README.md) contains the protocol, frozen inputs and reproduction commands. Each run has a unique directory with its own model outputs, scores and logs.

Result artifacts use synthetic scientific inputs. Store the complete run directories in the authorized project workspace. The index and reports point to the files in that workspace. Slurm and scoring logs remain local to the workspace and are excluded from Git.

- [EXP_002.01 grounded interpretation](EXP_002.01_grounded_interpretation/README.md) contains the historical CPU replay, constrained-decoding preflight, fresh paired comparison and its dispatch traces.
