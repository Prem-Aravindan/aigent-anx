# AIGENT Nexus

ANX starts and manages a room temperature forecast from a Scenario Card. The dashboard and the versioned HTTP API use the same workflow. This pre-pilot uses synthetic data to exercise the interfaces before integrating partner technologies for Month 6.

## Run the demo

Create a Python 3.12 environment, then run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m pilot0.serve
```

Open [Scenario Studio](http://127.0.0.1:8000) and run the default scenario. [ANX API docs](http://127.0.0.1:8000/docs), [ETN API docs](http://127.0.0.1:8001/docs) and [ACP API docs](http://127.0.0.1:8002/docs) are available while the services run. Each service runs in its own process. The equivalent container command is `docker compose up --build`.

The reference ETN supplies 2,880 synthetic indoor and outdoor temperature readings at 15-minute intervals for `demo-room`. ANX validates the history and starts exactly one ACP job. That job fits a lightweight ridge regression on earlier time windows and forecasts the requested horizon. ANX compares the peak forecast to the scenario threshold and returns the result and run trace. The fixture is a reproducible replay with fixed timestamps.

## API for partner components

| Service | Method and path | Behavior |
| --- | --- | --- |
| ANX | `POST /api/v1/runs` | Create a scenario run. Returns HTTP 202 with its ID and a status URL in the `Location` header. |
| ANX | `GET /api/v1/runs/{run_id}` | Get status, event trace, ACP job ID, and forecast when ready. |
| ETN | `GET /api/v1/rooms/{room_id}/history?days=30` | Return timestamped synthetic readings at 15-minute intervals. |
| ACP | `POST /api/v1/jobs` | Accept one job per ANX run ID. The body supplies the run ID, forecast horizon, and ETN history. |
| ACP | `GET /api/v1/jobs/{job_id}` | Return the current job status and, when completed, forecast points. |

```sh
curl -i http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: partner-demo-01' \
  -d '{"template":"room_temperature_forecast","room_id":"demo-room","horizon_minutes":60,"threshold_c":25}'
```

Poll the returned `Location` until status is `completed` or `failed`. The payload includes `result.exceeds_threshold` and `result.forecast.points` on success. A repeat with the same idempotency key and body returns the original run. Reusing that key with different inputs returns HTTP 409. Use a new key for each new scenario run.

The version 1 types, units, and validation constraints are exposed at `/openapi.json` on each service. All three also have `GET /healthz`. Use ISO 8601 timestamps with offsets and °C values. The forecast horizon is 15–120 minutes in 15-minute steps.

### Connect a partner service

Set `ETN_BASE_URL` or `ACP_BASE_URL` on ANX to the partner service origin. Implement the corresponding HTTP routes from the table. ANX accepts 7–30 days of contiguous synthetic history from the ETN. ACP must return the original run ID, the same job ID on each status request, and one forecast point for each requested interval after the last reading.

For a shared deployment, run the ANX API on a Python or container host with HTTPS, set `ANX_API_TOKEN`, and give authorized callers that token for the `Authorization: Bearer …` header. For authenticated partner endpoints, set `ANX_ETN_TOKEN` and `ANX_ACP_TOKEN` on ANX. The reference services read `ETN_API_TOKEN` and `ACP_API_TOKEN`. Keep these values in the hosting environment. The default local launcher binds to loopback. The web dashboard prompts for the ANX token if the API requires one.

Use one process per ANX or ACP database. SQLite retains run and job records. Set `ANX_DB_PATH` or `ACP_DB_PATH` to persistent volumes on a backend host. Interrupted work is marked failed at restart so a caller can submit a new run.

## Verify the integration

```sh
python -m unittest discover -s tests -v
```

The tests launch independent HTTP services and exercise one ACP job per scenario, the forecast contract, repeat submissions, and missing ETN data.

## Stage 2 experimental orchestration

The experimental branch adds an Approach A compiler alongside the Scenario Studio. Submit a typed Scenario Card to `POST /api/experimental/v1/runs` on ANX, then poll the returned `Location`. Like the partner run API, this endpoint supports bearer authentication and idempotency keys. Set `ANX_EXPERIMENT_DB_PATH` to choose the experimental run database. By default ANX creates it beside `ANX_DB_PATH` with an `.experimental.sqlite3` suffix.

| Scenario ID | Required parameters | Execution |
| --- | --- | --- |
| `room_temperature_forecast` | `room_id: "demo-room"`, `horizon_minutes` in 15-minute steps from 15 to 120, `threshold_c` in Celsius | ETN history and one ACP forecast job |
| `heart_rate_from_beats` | `subject_id: "demo-heart-01"`, `units: "seconds"`, strictly increasing `timestamps` | Mean RR calculation at ETN |
| `cyp2c9_phenotype` | `sample_id: "demo-pgx-01"`, `gene: "CYP2C9"`, `diplotype` using alleles `*1`, `*2`, or `*3` | Versioned CPIC Table 1 lookup at ETN |

```sh
curl -i http://127.0.0.1:8000/api/experimental/v1/runs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: stage2-heart-reference' \
  -d '{"scenario_id":"heart_rate_from_beats","parameters":{"subject_id":"demo-heart-01","units":"seconds","timestamps":[0,0.8,1.6,2.4,3.2]}}'
```

The registry pins each workflow, version and synthetic data scope. ETN's two local computation endpoints use the existing ETN authorization configuration. Use the existing test command to verify both APIs and the experimental failure paths on CPU.

### Qwen interpretation on VITO HPC

Run the interpreter inside an authorized allocation using the existing vLLM environment and local checkpoint. A ready proposal can be reviewed and then submitted as a Scenario Card. Invalid JSON, unsupported cards and clarification outcomes do not submit any execution.

```sh
QWEN_PY="$HOME/cardBot/cardBOT/.venv-serve/bin/python"
QWEN_CHECKPOINT="$HOME/cardBot/cardBOT/models/Qwen3.5-4B"
"$QWEN_PY" -m pilot0.stage2.interpretation --checkpoint "$QWEN_CHECKPOINT" \
  "Forecast demo-room for 45 minutes with a threshold of 24 degrees Celsius."
```

The benchmark uses 18 complete prompts, 4 incomplete prompts, 4 ambiguous prompts, and 4 unsupported prompts. Each prompt is interpreted three times. Submit a finite offline job from the repository root using the existing VITO account and partition, adjusting them for your allocation if necessary.

```sh
mkdir -p .pilot0/stage2
sbatch --account=developers --partition=gpu --gres=gpu:l40:1 \
  --cpus-per-task=4 --mem=24G --time=00:20:00 --output=.pilot0/stage2/qwen-%j.log \
  --wrap='set -eu; nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv; export OMP_NUM_THREADS=4; exec "$HOME/cardBot/cardBOT/.venv-serve/bin/python" -m pilot0.stage2.benchmark generate --checkpoint "$HOME/cardBot/cardBOT/models/Qwen3.5-4B" --output ".pilot0/stage2/raw-${SLURM_JOB_ID}.jsonl"'
```

With the local reference services running, score the raw JSONL in the normal ANX Python environment. Replace `JOB_ID` with the actual Slurm ID. Each score invocation takes a new output path and submits new run IDs. Use dedicated local reference databases for a benchmark run.

```sh
python -m pilot0.stage2.benchmark score \
  --source .pilot0/stage2/raw-JOB_ID.jsonl \
  --output .pilot0/stage2/report-JOB_ID.json
```

The score compares structured ANX runs with direct scientific references, measures raw and validated model outputs separately, and executes proposals that match the gold cards for complete cases. It scores false-ready outputs on negative cases without submitting them. Interpretation runs offline with the checkpoint's chat template and no permanent service. See [Stage 2 progress](progress.md) for measured results and scientific references.

## Stage 2 Experiment 02

The offline comparison runs the original, grounded single-pass, and two-stage Scenario Card interpreters against separate regression and held-out datasets. Its isolated scorer tests each candidate at the actual ANX authorization and dispatch boundary and verifies scientific outputs against frozen references. See [Experiment 02 reproduction and results](results/EXP-002_interpretation_optimization/README.md) and the [experiment index](results/experiment_index.csv).

## Stage 2 grounded text requests

EXP_002.01 adds an opt-in experimental endpoint at POST /api/experimental/v1/text-runs. The request supplies a prompt of up to 4,000 characters, and ANX invokes its trusted server-side interpreter. The route dispatches only after independent grounding and card validation. ANX returns a run location for a dispatched request and a decision for a request that needs clarification or is unsupported.

Configure ANX_API_TOKEN, ANX_EXPERIMENT_STRUCTURED_TOKEN and ANX_EXPERIMENT_TEXT_TOKEN with three distinct credentials. Set ANX_EXPERIMENT_TEXT_COMMAND to the trusted interpreter's command line in an authorized environment. The command receives the prompt on stdin and returns raw proposal JSON on stdout. ANX bounds the process to 240 seconds. The command is unnecessary when an in-process interpreter is injected. The legacy Scenario Studio uses its existing structured form and credential.

[EXP_002.01 protocol, preflight and reproduction](results/EXP_002.01_grounded_interpretation/README.md)

The completed EXP_002.01 comparison found that constrained decoding improved schema conformity, while both grounded arms tied the original at 18/90 end-to-end on valid held-out requests. [Comparison and recommendation](results/EXP_002.01_grounded_interpretation/runs/20261204_092336_2709338/comparison/report.md)

## Stage 2 semantic scenario compilation

EXP_002.02 keeps E4 as the baseline, adds an improved interpretation prompt in E5, and checks server-generated source selections for unchanged E5 cards in E6. The deterministic application gate remains responsible for authorization and dispatch. The experiment requires a passing GPU preflight before it opens the frozen held-out dataset. [Protocol, evidence and Slurm commands](results/EXP_002.02_semantic_scenario_compilation/README.md)

The completed EXP_002.02 run showed that semantic prompting improved raw card accuracy. The source verifier prevented an incorrect dispatch in the paired arm and substantially reduced valid completions. The comparison recommends proceeding with Approach B using verified structured Scenario Cards. [EXP_002.02 results](results/EXP_002.02_semantic_scenario_compilation/runs/20261204_105322_2709486/comparison/report.md)
