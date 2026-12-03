# Experiment 02 interpretation optimization

[Protocol](protocol.md) · [Experiment index](../experiment_index.csv)

E0 uses the original stage2-card-v1 prompt. E1 uses one call with registry schemas and quoted evidence. E2 uses a recognition call and, when a capability is selected, an extraction call with only its schema. The E1 and E2 gate verifies original evidence, normalized values and modality-specific card constraints. This experiment authorizes no implicit defaults. Clarification questions are assembled from the unresolved field names.

The 30 regression prompts and 48 held-out prompts are frozen with independent scientific reference cards, workflow plans and outputs. The run manifest records file hashes. The L1 references call the existing ridge model directly, H1 uses the mean RR calculation on the provided elapsed times, and H2 uses CPIC CYP2C9 Table 1. [WFDB heart-rate reference](https://wfdb.readthedocs.io/en/latest/processing.html#heart-rate) · [CPIC Table 1](https://files.cpicpgx.org/data/guideline/publication/NSAID/2020/32189324.pdf#page=2)

## Replay

From the repository root, submit the bounded GPU job using your authorized allocation. The defaults use the VITO Qwen checkpoint and vLLM runtime inspected for Experiment 01. Set ANX_QWEN_PYTHON and ANX_QWEN_CHECKPOINT if they are located elsewhere. The job creates its own results directory.

    sbatch scripts/exp02.sbatch

After Slurm completes, run the CPU scorer in an environment installed from requirements.txt. Use the actual directory for the new job.

    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 python -m pilot0.stage2.exp02_score --run-dir results/EXP-002_interpretation_optimization/runs/YYYYMMDD_HHMMSS_JOBID

The scorer exercises actual ANX intake and authorization for each parseable raw card. Instrumented ETN and ACP services record where the card would dispatch. The scaffold runs accepted, grounded cards through isolated local ANX, ETN and ACP applications backed by temporary databases. The decision to submit a proposal does not consult the gold case. Gold is used afterward for accuracy, false-acceptance and scientific comparisons. The isolated reference replays and all traces appear in the run directory.

The CPU scorer reports attempt and distinct-case rates. A distinct case counts as correct only when all three eligible repetitions match. An error counts at the case level if it occurs in any repetition. Latency uses p50 and p95 from the shared warm engine, with engine startup and scientific replay timings recorded separately. Total processing latency excludes the shadow audit and scheduler startup. Scientific latency measures in-process HTTP and workflow execution. It does not estimate partner network latency.

The grounding audit flags values that the implemented source grammar cannot verify. Some scientific requests use expressions beyond that grammar. The report distinguishes unsupported-by-parser fields from inferred values that lack support and conflict with a known gold value or fill a known missing field. Cases with no reliable field labels do not enter the invention denominator. The per-attempt report preserves the flagged fields. Grounding establishes provenance for extracted values. Authorization and broad user intent still depend on the interpreter's classification and application policy.
