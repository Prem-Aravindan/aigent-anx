n the Codespace, open Ports, right-click 8000, and choose Port Visibility → Public. Then share these two links.
Link	What partners can do
Scenario Studio	- https://miniature-space-acorn-qrqv46vg5j4h4wq6-8000.app.github.dev/
Enter the ANX demo token, click the temperature example, and press Send to watch the live ETN and ACP calls.

ANX API reference	- https://miniature-space-acorn-qrqv46vg5j4h4wq6-8000.app.github.dev/docs
Read the docs without a token. To run an API test, use Authorize with the demo token and try POST /api/v1/runs.


Share the demo token privately with testers. Port 8000 is enough for the end-to-end demo because ANX calls ETN and ACP inside the Codespace.

For partners building ETN or ACP, also share the partner integration guide. The live Swagger page documents ANX. The guide describes the endpoints that ETN and ACP need to implement. Partners will need read access to the private repo or a copy of the guide. When their components are ready, they can send you their service URLs so ANX can run the same scenario against them.

# AIGENT Nexus

ANX starts and manages a room temperature forecast from a Scenario Card. The dashboard and the versioned HTTP API use the same workflow. This pre-pilot uses synthetic data to exercise the interfaces before integrating partner technologies for Month 6.

## Run the demo

Create a Python 3.12 environment, then run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m pilot0.serve
```

Open [Scenario Studio](http://127.0.0.1:8000), select the room-temperature example, and press **Send**. Edit the threshold or forecast period to try a variation. The chat shows the parsed Scenario Card, live ETN and ACP calls, and the final forecast. [ANX API docs](http://127.0.0.1:8000/docs), [ETN API docs](http://127.0.0.1:8001/docs) and [ACP API docs](http://127.0.0.1:8002/docs) are available while the services run. Each service runs in its own process. The equivalent container command is `docker compose up --build`.

By default, the reference ETN supplies 2,880 synthetic indoor and outdoor temperature readings at 15-minute intervals for `demo-room`. ANX fetches the history as soon as a scenario starts, validates it, and submits one ACP job. ACP fits a ridge regression on earlier time windows and forecasts the requested horizon. ANX compares the peak forecast to the scenario threshold and returns the result and run trace. The fixture is a reproducible replay with fixed timestamps.

## API for partner components

| Service | Method and path | Behavior |
| --- | --- | --- |
| ANX | `POST /api/v1/runs` | Create a scenario run. Returns HTTP 202 with its ID and a status URL in the `Location` header. |
| ANX | `POST /api/v1/runs/from-prompt` | Parse an English temperature question from a JSON body with a `prompt` field, create the structured scenario, and start the run. |
| ANX | `GET /api/v1/runs/{run_id}` | Get status, event trace, ACP job ID, and forecast when ready. |
| ANX | `GET /api/v1/runs/{run_id}/events` | Stream run snapshots as server-sent events until the run completes or fails. |
| ETN | `GET /api/v1/rooms/{room_id}/history?days=30` | Return timestamped synthetic readings for the requested history window. |
| ACP | `POST /api/v1/jobs` | Accept one job per ANX run ID. The body supplies `run_id`, `horizon_minutes`, `forecast_interval_minutes`, and the ETN response as `history`. |
| ACP | `GET /api/v1/jobs/{job_id}` | Return the current job status and, when completed, forecast points. |

```sh
curl -i http://127.0.0.1:8000/api/v1/runs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: partner-demo-01' \
  -d '{"room_id":"demo-room","history_days":7,"horizon_minutes":60,"forecast_interval_minutes":30,"threshold_c":25}'
```

This requests seven days of ETN history and two forecast points, at 30 and 60 minutes after the latest reading. To try a denser source, launch the demo with `ETN_INTERVAL_MINUTES=5` and submit the example with `forecast_interval_minutes` set to `10` and a fresh idempotency key. This returns 2,016 ETN readings and six forecast points from a single ACP job.

Poll the returned `Location` until status is `completed` or `failed`. The payload includes `result.exceeds_threshold` and `result.forecast.points` on success. A repeat with the same idempotency key and body returns the original run. Reusing that key with different inputs returns HTTP 409. Use a new key for each new scenario run.

Prompt input supports one Celsius threshold and one forecast period. For example, the sample interprets “twenty-five degrees Celsius in the next hour” as 25 °C over 60 minutes. The room defaults to `demo-room`. Use “room ID: …” to specify a different room. An incomplete or ambiguous prompt returns HTTP 422 before any partner call.

The version 1 types and validation constraints are exposed at `/openapi.json` on each service. All three also have `GET /healthz`.

### Connect a partner service

Copy [`.env.example`](.env.example) to `.env` in the repository root. Set `ETN_BASE_URL` or `ACP_BASE_URL` to a partner's service origin. ANX appends the HTTP routes from the table. A blank URL selects that component's built-in demo service, so both URLs can stay blank to run the full demo. A blank partner token sends no authorization header to that partner.

Start the services from the directory containing `.env`. Each Python service reads it at startup, whether launched with `python -m pilot0.serve` or directly with Uvicorn. File entries, including blank partner settings, take precedence over exported variables. Omitted entries can use their environment values. ANX retains the host's demo sign-in token if `ANX_API_TOKEN` is blank. Restart after editing `.env`. The provided Compose configuration targets its two reference containers.

- **ETN** serves the requested lookback of 1–30 days, defaulting to 30. Return `dataset_id`, `room_id`, `synthetic: true`, and `readings` with `at`, `indoor_c`, and `outdoor_c`. Use °C and strictly increasing ISO 8601 timestamps with offsets. Set `interval_minutes` to describe regular sampling (1–1,440 minutes). Omit it or return `null` for irregular or gapped readings. The reference ETN cadence is configured on the ETN service with `ETN_INTERVAL_MINUTES`.
- **ACP** returns the original run ID, a stable job ID, and one forecast point per requested interval after the last ETN timestamp, through the horizon. The structured API supports horizons and intervals of 1–120 minutes, with the horizon a whole multiple of the interval. The defaults are a 60-minute horizon and 15-minute forecast points. Scenario Studio uses the default interval.
- **Reference ACP** fits on the requested forecast interval, interpolating between observations in the latest segment where no gap exceeds that interval. It needs at least eight training inputs plus one reading per forecast step in that segment. If the history is too sparse or short, it reports a failed job with guidance in the job's `error` field. Partner ACPs can train or predict at their own resolution as long as they return the requested timestamps.

For a shared deployment, run the ANX API on a Python or container host with HTTPS, set `ANX_API_TOKEN`, and give authorized callers that token for the `Authorization: Bearer …` header. Use `ANX_ETN_TOKEN` and `ANX_ACP_TOKEN` for partner services that require a bearer token. The reference services read `ETN_API_TOKEN` and `ACP_API_TOKEN`. Keep real tokens in the private `.env` file or the hosting environment. Git ignores `.env`. The default local launcher binds to loopback.

Over HTTPS, Scenario Studio asks for the token once per browser, then uses a signed, host-only session cookie for up to 30 days. **Sign out** removes the cookie from that browser. Changing `ANX_API_TOKEN` invalidates earlier browser sessions. To authorize a partner script, send the bearer token on every request.

Use one process per ANX or ACP database. SQLite retains run and job records. Set `ANX_DB_PATH` or `ACP_DB_PATH` to persistent volumes on a backend host. Interrupted work is marked failed at restart so a caller can submit a new run.

## Verify the integration

```sh
python -m unittest discover -s tests -v
```

The tests launch independent HTTP services and exercise the default demo, different ETN and ACP intervals, irregular ETN readings, repeat submissions, and missing ETN data.
