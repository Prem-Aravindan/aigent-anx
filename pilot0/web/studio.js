"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("scenario-form");
const button = byId("run");
const canvas = byId("chart");
const clock = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
let plottedRun;

function scenario() {
  return {
    template: "room_temperature_forecast",
    room_id: byId("room").value,
    threshold_c: byId("threshold").valueAsNumber,
    horizon_minutes: Number(byId("horizon").value),
  };
}

function updateQuestion() {
  const current = scenario();
  const threshold = Number.isFinite(current.threshold_c) ? current.threshold_c : "the selected threshold";
  const horizon = current.horizon_minutes === 60 ? "hour" : `${current.horizon_minutes} minutes`;
  byId("scenario-question").textContent = `Will this room exceed ${threshold} °C in the next ${horizon}?`;
}

async function request(url, options = {}) {
  const headers = new Headers(options.headers);
  const token = byId("api-token").value.trim();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(url, { ...options, headers, signal: AbortSignal.timeout(10000) });
  if (response.status === 401) {
    byId("token-field").hidden = false;
    byId("api-token").focus();
    throw new Error("Enter the ANX access token and run the scenario again.");
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(typeof problem.detail === "string" ? problem.detail : `The request failed (HTTP ${response.status}).`);
  }
  return await response.json();
}

function status(state, text = state) {
  const label = byId("status");
  label.className = `status ${state}`;
  label.textContent = text[0].toUpperCase() + text.slice(1);
}

function message(text, error = false) {
  const label = byId("forecast-message");
  label.textContent = text;
  label.classList.toggle("error", error);
}

function display(run) {
  status(run.status);
  const trace = byId("trace");
  trace.replaceChildren(...run.events.map((entry) => {
    const item = document.createElement("li");
    const time = document.createElement("time");
    time.dateTime = entry.at;
    time.textContent = clock.format(new Date(entry.at));
    item.append(time, entry.message);
    return item;
  }));
  const link = byId("run-link");
  link.href = `/api/v1/runs/${run.id}`;
  link.hidden = Boolean(byId("api-token").value.trim());
  if (run.status === "failed") {
    message(run.error, true);
    return;
  }
  if (run.status !== "completed") {
    message("The workflow is running.");
    return;
  }

  const result = run.result;
  message(result.exceeds_threshold ? "The forecast exceeds the threshold." : "The forecast stays at or below the threshold.");
  byId("peak").textContent = `${result.peak_c.toFixed(1)} °C`;
  byId("result-threshold").textContent = `${run.scenario.threshold_c} °C`;
  byId("readings").textContent = result.reading_count.toLocaleString("en-GB");
  byId("forecast-values").replaceChildren(...result.forecast.points.map((point) => {
    const row = document.createElement("tr");
    row.insertCell().textContent = clock.format(new Date(point.at));
    row.insertCell().textContent = point.temperature_c.toFixed(2);
    return row;
  }));
  byId("result").hidden = false;
  plottedRun = run;
  drawChart();
}

function drawChart() {
  if (!plottedRun) return;
  const { result, scenario: current } = plottedRun;
  const history = result.recent_observations.map((point) => ({ at: point.at, temperature_c: point.indoor_c }));
  const points = [...history, ...result.forecast.points];
  const temperatures = points.map((p) => p.temperature_c);
  const min = Math.floor(Math.min(current.threshold_c, ...temperatures)) - 1;
  const max = Math.ceil(Math.max(current.threshold_c, ...temperatures)) + 1;
  const bounds = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = bounds.width * ratio;
  canvas.height = bounds.height * ratio;
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);
  const left = 43;
  const right = bounds.width - 12;
  const top = 14;
  const bottom = bounds.height - 27;
  const x = (index) => left + (index / (points.length - 1)) * (right - left);
  const y = (value) => bottom - ((value - min) / (max - min)) * (bottom - top);

  function line(coords, color, width = 1) {
    context.beginPath();
    context.moveTo(...coords[0]);
    for (const point of coords.slice(1)) context.lineTo(...point);
    context.strokeStyle = color;
    context.lineWidth = width;
    context.stroke();
  }

  context.font = "11px system-ui";
  context.fillStyle = "#526780";
  context.textAlign = "right";
  for (let i = 0; i <= 4; i += 1) {
    const value = min + i * (max - min) / 4;
    line([[left, y(value)], [right, y(value)]], "#e3eaf2");
    context.fillText(`${Number(value.toFixed(1))}°`, left - 7, y(value) + 4);
  }
  const split = history.length - 1;
  context.setLineDash([5, 4]);
  line([[left, y(current.threshold_c)], [right, y(current.threshold_c)]], "#a9472c", 1.5);
  context.setLineDash([]);
  const coordinates = temperatures.map((value, index) => [x(index), y(value)]);
  line(coordinates.slice(0, split + 1), "#435d78", 2);
  line(coordinates.slice(split), "#166bce", 2.5);
  for (const point of coordinates.slice(split + 1)) {
    context.beginPath();
    context.arc(...point, 3.5, 0, Math.PI * 2);
    context.fillStyle = "#166bce";
    context.fill();
  }
  context.fillStyle = "#526780";
  context.textAlign = "left";
  context.fillText(clock.format(new Date(points[0].at)), left, bottom + 18);
  context.textAlign = "center";
  context.fillText(clock.format(new Date(points[split].at)), x(split), bottom + 18);
  context.textAlign = "right";
  context.fillText(clock.format(new Date(points.at(-1).at)), right, bottom + 18);
}

form.addEventListener("input", updateQuestion);
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  byId("result").hidden = true;
  byId("run-link").hidden = true;
  byId("trace").replaceChildren();
  plottedRun = undefined;
  status("queued", "Starting");
  message("Submitting the scenario to ANX.");
  try {
    const headers = { "Content-Type": "application/json" };
    if (crypto.randomUUID) headers["Idempotency-Key"] = crypto.randomUUID();
    let run = await request("/api/v1/runs", {
      method: "POST",
      headers,
      body: JSON.stringify(scenario()),
    });
    display(run);
    const deadline = Date.now() + 55000;
    while (run.status === "queued" || run.status === "running") {
      if (Date.now() > deadline) throw new Error("The run is taking longer than expected. Check its status using the run ID.");
      await new Promise((resolve) => setTimeout(resolve, 400));
      run = await request(`/api/v1/runs/${run.id}`);
      display(run);
    }
  } catch (error) {
    status("failed", "Request error");
    message(error.message, true);
  } finally {
    button.disabled = false;
  }
});
new ResizeObserver(drawChart).observe(canvas);
