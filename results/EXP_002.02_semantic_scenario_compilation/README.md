# EXP_002.02 semantic scenario compilation

[Protocol](protocol.md) · [Frozen dataset manifest](datasets/dataset_manifest.json) · [CPU preflight](preflight/summary.md) · [Experiment index](../experiment_index.csv)

E4 reuses the previous system prompt, constrained Scenario Card schema, and application grounding. E5 changes the interpretation prompt and uses the same schema and gate. E6 reuses every E5 interpretation verbatim. It adds one constrained source-selection call for each typed ready card.

The semantic stage proposes source quotes and applicability labels. ANX checks the original prompt, normalizes quoted quantities, checks competing values and independently enforces the scientific contracts and authorization before issuing a run. Semantic outcomes that lack usable evidence require clarification. The experimental text route activates E6 only when a trusted source selector is injected server-side. The HTTP client supplies the original prompt. Structured intake retains its separate credential scope.

The deterministic gate supports a limited set of expressions. It can recognize explicit replacements, selected scoped exclusions, and number-word temperatures. The fresh benchmark measures the combined effect of this verification layer and semantic source selection. A paired E5/E6 result holds interpretation and science fixed. It cannot attribute all gains to the second model call alone.

## Reproduce the CPU checks

Run from the repository root with the existing Qwen Python environment. CPU scoring uses its installed jsonschema package. The archived test and CPU preflight files are part of the frozen configuration. Reproduce into a new output path to preserve them.

    qwen_py="$HOME/cardBot/cardBOT/.venv-serve/bin/python"
    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 "$qwen_py" -m unittest discover -s tests -v
    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 "$qwen_py" -m pilot0.stage2.exp022_preflight --output /tmp/anx-exp022-cpu-reproduction.json

## Run the GPU preflight

The user submits the preflight on an authorized VITO allocation. It compares E4 and E5 on 15 development prompts and tests E6 on 16 independently annotated source controls. These inputs are distinct from the 60-case heldout_v3 benchmark. A compiled schema and fixed-source CPU test establish the wiring. The GPU preflight measures what Qwen actually selects.

    root=results/EXP_002.02_semantic_scenario_compilation
    preflight_job=$(sbatch --parsable --time=00:10:00 --job-name=anx-exp022-preflight scripts/exp022.sbatch preflight)
    preflight_job=$(printf '%s' "$preflight_job" | cut -d ';' -f 1)
    sacct -j "$preflight_job" -X -o JobID,State,ExitCode,Elapsed

When Slurm reports COMPLETED with exit code 0:0, run the CPU scorer once. If using a new shell, first restore the two paths and the job ID.

    qwen_py="$HOME/cardBot/cardBOT/.venv-serve/bin/python"
    preflight_run=$(find "$root/preflight/runs" -mindepth 1 -maxdepth 1 -type d -name "*_$preflight_job" -print -quit)
    test -f "$preflight_run/manifest.json" && OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 \
        "$qwen_py" -m pilot0.stage2.exp022_score --run-dir "$preflight_run"

Read the summary in the preflight run directory. The scorer records both passed and blocked runs in the experiment index. A successful gate requires a gain in correctly accepted source controls, observed exclusion of superseded information, working structured generation, non-regression of scientific controls and zero incorrectly dispatched candidates. Preserve a blocked run and inspect its artifacts before considering a revision.

## Run the held-out comparison only after the gate passes

Use the passing, scored preflight directory. Generation verifies the preflight manifest and artifact hashes before opening heldout_v3. Frozen executable sources, schemas, prompts, and labelled inputs must match the tracked snapshot. The experiment index can contain the scored preflight entry.

    job_id=$(sbatch --parsable scripts/exp022.sbatch generate "$preflight_run")
    job_id=$(printf '%s' "$job_id" | cut -d ';' -f 1)
    sacct -j "$job_id" -X -o JobID,State,ExitCode,Elapsed

After successful completion, score the unique run directory.

    run_dir=$(find "$root/runs" -mindepth 1 -maxdepth 1 -type d -name "*_$job_id" -print -quit)
    test -f "$run_dir/manifest.json" && OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 \
        "$qwen_py" -m pilot0.stage2.exp022_score --run-dir "$run_dir"

The final comparison records 180 attempts per approach, with E6's additional model-call count depending on how many E5 responses contain valid ready cards. The reporter records raw and verified outcomes, actually dispatched workflows, tokens, latency, paired comparisons, and per-case failure evidence. It does not initiate another experiment. The authorized default uses the same Qwen checkpoint and installed vLLM/XGrammar runtime. Set ANX_QWEN_PYTHON and ANX_QWEN_CHECKPOINT if those paths differ on your allocation.

## Completed comparison

GPU preflight 2709465 passed, and held-out job 2709486 completed on 4 December 2026. E5 raised exact raw cards from 48/108 to 84/108 under the unchanged E4 grounding gate. E6 blocked the three incorrect E5 dispatches and reduced valid end-to-end completions from 54/108 to 30/108. All 36 independently labelled structured controls passed. E6's additional cost and lost completions support moving to Approach B with verified structured Scenario Cards. [GPU preflight](preflight/runs/20261204_101218_2709465/summary.md) · [Held-out comparison](runs/20261204_105322_2709486/comparison/report.md) · [Case-level failure analysis](runs/20261204_105322_2709486/comparison/failure_analysis.md)
