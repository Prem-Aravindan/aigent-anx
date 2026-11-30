"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("scenario-form");
const promptInput = byId("scenario-prompt");
const send = byId("send");
const sample = byId("sample");
const token = byId("api-token");
const conversation = byId("conversation");
const newSession = byId("new-session");
const signOut = byId("sign-out");
const clock = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "UTC",
});
const labels = { queued: "Queued", running: "Running", completed: "Completed", failed: "Failed" };
let busy = false;
let retry;
const charts = new ResizeObserver((entries) => {
  for (const entry of entries) drawChart(entry.target, entry.target.forecastRun);
});

class RequestError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(url, options = {}, timeout = 10000) {
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(timeout) });
  if (response.status === 401) {
    throw new RequestError(401, "Enter the ANX access token below and send the scenario again.");
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    const detail = typeof problem.detail === "string" ? problem.detail
      : "The request failed (HTTP " + response.status + ").";
    throw new RequestError(response.status, detail);
  }
  return response;
}

async function rememberBrowser() {
  const enteredToken = token.value.trim();
  if (!enteredToken) return;
  try {
    await request("/api/v1/session", {
      method: "POST", headers: { Authorization: "Bearer " + enteredToken },
    });
  } finally {
    token.value = "";
  }
  byId("token-field").hidden = true;
  signOut.hidden = false;
}

async function restoreBrowserSession() {
  try {
    const { active } = await (await request("/api/v1/session")).json();
    if (active) signOut.hidden = false;
  } catch {
    // If the server is temporarily unavailable, the next Send can retry.
  }
}

function updateComposer() {
  send.disabled = busy || !promptInput.value.trim();
  sample.disabled = busy;
  newSession.disabled = busy;
  signOut.disabled = busy;
}

function followLatest() {
  window.requestAnimationFrame(() => window.scrollTo(0, document.documentElement.scrollHeight));
}

function createTurn(text) {
  const turn = byId("turn-template").content.firstElementChild.cloneNode(true);
  turn.querySelector(".user-message").textContent = text;
  conversation.append(turn);
  conversation.hidden = false;
  byId("intro").hidden = true;
  byId("studio").classList.add("chat-active");
  newSession.hidden = false;
  followLatest();
  return turn;
}

function showState(turn, state, message, isError = false, label = labels[state]) {
  const status = turn.querySelector(".status");
  status.dataset.state = state;
  if (status.textContent !== label) status.textContent = label;
  const answer = turn.querySelector(".answer-message");
  if (answer.textContent !== message) answer.textContent = message;
  answer.classList.toggle("error", isError);
}

function appendEvent(log, entry) {
  const row = document.createElement("li");
  const time = document.createElement("time");
  time.dateTime = entry.at;
  time.textContent = clock.format(new Date(entry.at));
  time.title = "UTC";
  const content = document.createElement("div");
  content.textContent = entry.message;
  if (entry.call) {
    const { service, method, path, status_code, elapsed_ms } = entry.call;
    const code = document.createElement("code");
    const parts = [service, method, path];
    if (status_code != null) parts.push(String(status_code));
    if (elapsed_ms != null) parts.push(String(elapsed_ms) + " ms");
    code.textContent = parts.join(" ");
    if (status_code >= 400) code.dataset.httpError = "";
    content.append(code);
  }
  row.append(time, content);
  log.append(row);
}

function renderRun(turn, run) {
  const nearBottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 140;
  const card = turn.querySelector(".scenario-card");
  card.querySelector("[data-room]").textContent = run.scenario.room_id;
  card.querySelector("[data-horizon]").textContent = run.scenario.horizon_minutes + " min";
  card.querySelector("[data-threshold]").textContent = run.scenario.threshold_c + " °C";
  card.hidden = false;
  const trace = turn.querySelector(".trace");
  const log = turn.querySelector(".trace-list");
  const followingTrace = log.scrollHeight - log.scrollTop - log.clientHeight < 50;
  for (const entry of run.events.slice(log.childElementCount)) appendEvent(log, entry);
  trace.hidden = false;
  if (followingTrace) log.scrollTop = log.scrollHeight;
  const id = turn.querySelector(".run-id");
  id.textContent = "Run " + run.id;
  if (run.acp_job_id) id.textContent += " / ACP job " + run.acp_job_id;
  id.hidden = false;

  if (run.status === "failed") {
    showState(turn, "failed", run.error || "ANX could not complete the scenario.", true);
  } else if (run.status === "completed") {
    const result = run.result;
    const peak = result.peak_c.toFixed(2) + " °C";
    const threshold = run.scenario.threshold_c + " °C";
    showState(turn, "completed", result.exceeds_threshold
      ? "The room is forecast to reach " + peak + ", above the " + threshold + " threshold."
      : "The forecast peaks at " + peak + " and stays at or below " + threshold + ".");
    const forecast = turn.querySelector(".forecast");
    forecast.querySelector("[data-peak]").textContent = peak;
    forecast.querySelector("[data-limit]").textContent = threshold;
    forecast.querySelector("[data-readings]").textContent = result.reading_count.toLocaleString("en-GB");
    const values = forecast.querySelector(".forecast-values");
    for (const point of result.forecast.points) {
      const row = values.insertRow();
      row.insertCell().textContent = clock.format(new Date(point.at));
      row.insertCell().textContent = point.temperature_c.toFixed(2);
    }
    forecast.hidden = false;
    const canvas = forecast.querySelector(".chart");
    canvas.forecastRun = run;
    drawChart(canvas, run);
    charts.observe(canvas);
  } else {
    showState(turn, run.status, "I created your scenario card. Follow the workflow below.");
  }
  if (nearBottom) followLatest();
}

function finished(run) {
  return run.status === "completed" || run.status === "failed";
}

async function followRun(initial, onRun) {
  let latest = initial;
  if (finished(latest)) return;
  const url = "/api/v1/runs/" + initial.id;
  const deadline = Date.now() + 55000;
  try {
    const response = await request(url + "/events", { headers: { Accept: "text/event-stream" } }, 50000);
    if (!response.headers.get("Content-Type")?.startsWith("text/event-stream")) {
      throw new Error("Expected a live run stream.");
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffered = "";
    try {
      while (!finished(latest)) {
        const { done, value } = await reader.read();
        if (done) break;
        buffered += value;
        let boundary;
        while ((boundary = buffered.indexOf("\n\n")) >= 0) {
          const frame = buffered.slice(0, boundary);
          buffered = buffered.slice(boundary + 2);
          if (!frame.startsWith("data: ")) continue;
          latest = JSON.parse(frame.slice(6));
          onRun(latest);
        }
      }
    } finally {
      await reader.cancel().catch(() => {});
    }
  } catch (error) {
    if (error instanceof RequestError && error.status === 401) throw error;
    // A proxy can buffer or interrupt a stream. The run record still holds every event.
  }

  while (!finished(latest) && Date.now() < deadline) {
    latest = await (await request(url)).json();
    onRun(latest);
    if (!finished(latest)) await new Promise((resolve) => setTimeout(resolve, 300));
  }
  if (!finished(latest)) throw new Error("The run is still in progress. Send the same scenario to reconnect.");
}

sample.addEventListener("click", () => {
  promptInput.value = sample.querySelector(".sample-prompt").textContent.trim();
  updateComposer();
  promptInput.focus();
});
promptInput.addEventListener("input", updateComposer);
promptInput.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (!send.disabled) form.requestSubmit();
});
signOut.addEventListener("click", async () => {
  busy = true;
  updateComposer();
  const feedback = byId("access-feedback");
  try {
    await request("/api/v1/session", { method: "DELETE" });
    window.location.reload();
  } catch {
    feedback.textContent = "Sign-out failed. Please try again.";
    feedback.hidden = false;
  } finally {
    busy = false;
    updateComposer();
  }
});
restoreBrowserSession();
newSession.addEventListener("click", () => {
  charts.disconnect();
  retry = undefined;
  conversation.replaceChildren();
  conversation.hidden = true;
  byId("intro").hidden = false;
  byId("studio").classList.remove("chat-active");
  newSession.hidden = true;
  sample.hidden = false;
  promptInput.value = "";
  updateComposer();
  window.scrollTo(0, 0);
  promptInput.focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = promptInput.value.trim();
  if (!text || busy) return;
  const attempt = retry?.text === text ? retry : {
    text, turn: createTurn(text), key: crypto.randomUUID(),
  };
  retry = attempt;
  busy = true;
  updateComposer();
  showState(attempt.turn, "queued", "Reading your scenario…", false, "Preparing");
  try {
    await rememberBrowser();
    const response = await request("/api/v1/runs/from-prompt", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Idempotency-Key": attempt.key },
      body: JSON.stringify({ prompt: text }),
    });
    const run = await response.json();
    promptInput.value = "";
    byId("token-field").hidden = true;
    sample.hidden = true;
    renderRun(attempt.turn, run);
    await followRun(run, (update) => renderRun(attempt.turn, update));
    retry = undefined;
  } catch (error) {
    if (error instanceof RequestError && error.status === 401) {
      byId("token-field").hidden = false;
      signOut.hidden = true;
      token.focus();
    } else if (error instanceof RequestError && error.status < 500) {
      retry = undefined;
    }
    if (!promptInput.value) promptInput.value = text;
    showState(attempt.turn, "failed", error.message, true,
      error instanceof RequestError && error.status === 422 ? "Needs input" : "Request error");
    followLatest();
  } finally {
    busy = false;
    updateComposer();
  }
});

function drawChart(canvas, run) {
  const { result, scenario: current } = run;
  const history = result.recent_observations.map((point) => ({ at: point.at, temperature_c: point.indoor_c }));
  const points = [...history, ...result.forecast.points];
  const times = points.map((point) => Date.parse(point.at));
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
  const x = (index) => left + ((times[index] - times[0]) / (times.at(-1) - times[0])) * (right - left);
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
  if (x(split) - left > 60 && right - x(split) > 60) {
    context.textAlign = "center";
    context.fillText(clock.format(new Date(points[split].at)), x(split), bottom + 18);
  }
  context.textAlign = "right";
  context.fillText(clock.format(new Date(points.at(-1).at)), right, bottom + 18);
}
