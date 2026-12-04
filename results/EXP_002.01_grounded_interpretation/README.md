# EXP_002.01 grounded scenario interpretation

[Protocol](protocol.md) · [Frozen dataset manifest](datasets/dataset_manifest.json) · [Experiment index](../experiment_index.csv)

E0 uses the original prompt, unconstrained decoding and typed validation. E3 uses byte-identical E0 responses and verifies every required value against the prompt before execution. E4 uses the original prompt and vLLM structured generation against the registered card schema, then uses the E3 gate. The generation schema expresses the original forecast horizon grid as an equivalent integer enum because the installed XGrammar backend cannot enforce numeric multipleOf. The registered scientific implementation and structural validators stay in force.

The two previously inspected datasets are regression evidence. Replay the 234 saved EXP-002 E0 responses through E3 on CPU, and reserve the independently authored 48-case held-out set for the final comparison.

## Reproduction on VITO HPC

Run from the repository root. The CPU score command uses the existing vLLM Python environment for its installed jsonschema dependency. Scientific services execute in process in a synthetic sandbox.

    QWEN_PY="$HOME/cardBot/cardBOT/.venv-serve/bin/python"
    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 "$QWEN_PY" -m pilot0.stage2.exp021_score --replay --replay-output /tmp/anx-exp021-replay.json
    sbatch --time=00:10:00 --job-name=anx-exp021-smoke scripts/exp021.sbatch smoke

The recorded smoke test passed. From the frozen experimental branch, submit the held-out comparison in your authorized GPU allocation and save the job ID.

    job_id=$(sbatch --parsable scripts/exp021.sbatch generate)
    job_id=$(printf '%s' "$job_id" | cut -d ';' -f 1)
    sacct -j "$job_id" -X -o JobID,State,ExitCode,Elapsed

After the job reports COMPLETED with exit code 0:0, run the CPU scorer once. If using a new shell, set job_id to the recorded ID first.

    QWEN_PY="$HOME/cardBot/cardBOT/.venv-serve/bin/python"
    run_dir=$(find results/EXP_002.01_grounded_interpretation/runs -mindepth 1 -maxdepth 1 -type d -name "*_$job_id" -print -quit)
    test -f "$run_dir/manifest.json" && OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 "$QWEN_PY" -m pilot0.stage2.exp021_score --run-dir "$run_dir"

The scorer checks frozen hashes, loads paired outputs, records raw and validated results, and appends the index. E3 and E0 use identical responses; E3 performs zero model calls. The engine is shared by E0 and E4 with alternating call order. Workflow and grounding timings reflect the isolated local ANX path. E0 shadow timings include instrumentation and should not be read as partner network measurements.

The experimental text endpoint takes only the original prompt. It requires separate legacy, structured and text credentials and a trusted server-side interpreter. Grounding is a conservative source check with explicit handling of selected correction, negation, ambiguity and quantity forms. It cannot infer every relationship between words and facts in the request.

[Preflight evidence](preflight/summary.md) · [vLLM 0.34.0 structured outputs](https://docs.vllm.ai/en/v0.34.0/features/structured_outputs/)

## Completed comparison

Job 2709338 completed on 4 December 2026. All three arms achieved 18/90 end-to-end on valid held-out attempts. E4 improved schema validity from 138/144 to 144/144 with the same model statuses and cards. E3 and E4 rejected 15 exact raw cards at grounding and three at the negation guard. All 30 structured scientific controls and all completed model-driven runs matched. [Comparison report](runs/20261204_092336_2709338/comparison/report.md) · [Failure analysis](runs/20261204_092336_2709338/comparison/failure_analysis.md)
