# AIGENT Nexus

ANX starts and manages a room temperature forecast from a Scenario Card. The dashboard and the versioned HTTP API use the same workflow. This pre-pilot uses synthetic data to exercise the interfaces before integrating partner technologies for Month 6.

## Run the demo

Create a Python 3.12 environment, then run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m pilot0.serve
```

Open [Scenario Studio](http://127.0.0.1:8000), select the room-temperature example, and press **Send**. Edit the threshold or forecast period to try a variation. The chat shows the parsed Scenario Card, live ETN and ACP calls, and the final forecast. [ANX API docs](http://127.0.0.1:8000/docs), [ETN API docs](http://127.0.0.1:8001/docs) and [ACP API docs](http://127.0.0.1:8002/docs) are available while the services run. Each service runs in its own process. The equivalent container command is `docker compose up --build`.

The reference ETN supplies 2,880 synthetic indoor and outdoor temperature readings at 15-minute intervals for `demo-room`. ANX validates the history and starts exactly one ACP job. That job fits a lightweight ridge regression on earlier time windows and forecasts the requested horizon. ANX compares the peak forecast to the scenario threshold and returns the result and run trace. The fixture is a reproducible replay with fixed timestamps.

## API for partner components

| Service | Method and path | Behavior |
| --- | --- | --- |
| ANX | `POST /api/v1/runs` | Create a scenario run. Returns HTTP 202 with its ID and a status URL in the `Location` header. |
| ANX | `POST /api/v1/runs/from-prompt` | Parse an English temperature question from a JSON body with a `prompt` field, create the structured scenario, and start the run. |
| ANX | `GET /api/v1/runs/{run_id}` | Get status, event trace, ACP job ID, and forecast when ready. |
| ANX | `GET /api/v1/runs/{run_id}/events` | Stream run snapshots as server-sent events until the run completes or fails. |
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

Prompt input supports one Celsius threshold and one forecast period. For example, the sample interprets “twenty-five degrees Celsius in the next hour” as 25 °C over 60 minutes. The room defaults to `demo-room`. Use “room ID: …” to specify a different room. An incomplete or ambiguous prompt returns HTTP 422 before any partner call.

The version 1 types, units, and validation constraints are exposed at `/openapi.json` on each service. All three also have `GET /healthz`. Use ISO 8601 timestamps with offsets and °C values. The forecast horizon is 15–120 minutes in 15-minute steps.

### Connect a partner service

Set `ETN_BASE_URL` or `ACP_BASE_URL` on ANX to the partner service origin. Implement the corresponding HTTP routes from the table. ANX accepts 7–30 days of contiguous synthetic history from the ETN. ACP must return the original run ID, the same job ID on each status request, and one forecast point for each requested interval after the last reading.

For a shared deployment, run the ANX API on a Python or container host with HTTPS, set `ANX_API_TOKEN`, and give authorized callers that token for the `Authorization: Bearer …` header. For authenticated partner endpoints, set `ANX_ETN_TOKEN` and `ANX_ACP_TOKEN` on ANX. The reference services read `ETN_API_TOKEN` and `ACP_API_TOKEN`. Keep these values in the hosting environment. The default local launcher binds to loopback.

Over HTTPS, Scenario Studio asks for the token once per browser, then uses a signed, host-only session cookie for up to 30 days. **Sign out** removes the cookie from that browser. Changing `ANX_API_TOKEN` invalidates earlier browser sessions. To authorize a partner script, send the bearer token on every request.

Use one process per ANX or ACP database. SQLite retains run and job records. Set `ANX_DB_PATH` or `ACP_DB_PATH` to persistent volumes on a backend host. Interrupted work is marked failed at restart so a caller can submit a new run.

## Verify the integration

```sh
python -m unittest discover -s tests -v
```

The tests launch independent HTTP services and exercise one ACP job per scenario, the forecast contract, repeat submissions, and missing ETN data.
