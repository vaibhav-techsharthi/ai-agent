/**
 * client.js — Browser-side logic for the XYZ Plant dashboard.
 * Connects to the Node server via Socket.io, renders sensor gauges,
 * drives the four agent cards, and logs every event.
 */

const socket = io();

// ── DOM handles ──────────────────────────────────────────────────────────
const $sensorSelect   = document.getElementById("sensor-select");
const $causeInput     = document.getElementById("cause-input");
const $intensityRange = document.getElementById("intensity-range");
const $intensityLabel = document.getElementById("intensity-label");
const $triggerBtn     = document.getElementById("trigger-btn");
const $triggerNote    = document.getElementById("trigger-note");
const $engineStatus   = document.getElementById("engine-status");
const $geminiStatus   = document.getElementById("gemini-status");
const $connStatus     = document.getElementById("conn-status");
const $pipelineState  = document.getElementById("pipeline-state");
const $sensorGrid     = document.getElementById("sensor-grid");
const $a1Body         = document.getElementById("agent1-body");
const $a2Body         = document.getElementById("agent2-body");
const $a3Body         = document.getElementById("agent3-body");
const $a4Body         = document.getElementById("agent4-body");
const $emBanner       = document.getElementById("emergency-banner");
const $emSensor       = document.getElementById("em-sensor");
const $emAction       = document.getElementById("em-action");
const $eventLog       = document.getElementById("event-log");

// ── State ────────────────────────────────────────────────────────────────
let sensors = {};   // name → {name, unit, normal_min, normal_max, critical_low, critical_high, value}
let busy = false;

// ── Utilities ────────────────────────────────────────────────────────────

function ts() {
  const d = new Date();
  return d.toTimeString().slice(0, 8);
}

function logEntry(eventName, msg, colorClass = "") {
  const el = document.createElement("div");
  el.className = "log-entry";
  el.innerHTML = `<span class="log-ts">${ts()}</span>`
    + `<span class="log-event">${eventName}</span>`
    + `<span class="log-msg ${colorClass}">${msg}</span>`;
  $eventLog.prepend(el);
  // keep max 200 entries
  while ($eventLog.children.length > 200) $eventLog.removeChild($eventLog.lastChild);
}

function sevClass(s) {
  return { LOW: "sev-LOW", WARNING: "sev-WARNING", HIGH: "sev-HIGH", CRITICAL: "sev-CRITICAL" }[s] || "";
}
function sevBadge(s) {
  return `<span class="sev ${sevClass(s)}">${s}</span>`;
}
function alertClass(l) {
  return `alert-${l}`;
}

function setStatus($el, text, state) {
  $el.textContent = text;
  $el.className = `badge ${state}`;
}

// ── Sensor grid ──────────────────────────────────────────────────────────

function buildSensorGrid() {
  $sensorGrid.innerHTML = "";
  $sensorSelect.innerHTML = "";

  for (const s of Object.values(sensors)) {
    // gauge card
    const card = document.createElement("div");
    card.className = "sensor-gauge";
    card.id = `gauge-${s.name}`;
    card.innerHTML = `
      <div class="gauge-name">${s.name.replace(/_/g, " ")}</div>
      <div class="gauge-value" id="gv-${s.name}">${s.value.toFixed(2)}</div>
      <div class="gauge-unit">${s.unit}</div>
      <div class="gauge-range">[${s.normal_min} – ${s.normal_max}]</div>
      <div class="gauge-bar"><div class="gauge-fill" id="gf-${s.name}"></div></div>`;
    $sensorGrid.appendChild(card);
    updateGauge(s.name, s.value, false);

    // dropdown option
    const opt = document.createElement("option");
    opt.value = s.name;
    opt.textContent = `${s.name.replace(/_/g, " ")} (${s.unit})`;
    $sensorSelect.appendChild(opt);
  }
}

function updateGauge(name, value, anomalous) {
  const s = sensors[name];
  if (!s) return;
  s.value = value;

  const $v = document.getElementById(`gv-${name}`);
  const $f = document.getElementById(`gf-${name}`);
  const $c = document.getElementById(`gauge-${name}`);
  if (!$v) return;

  $v.textContent = value.toFixed(2);

  // fill ratio relative to critical range
  const lo = s.critical_low, hi = s.critical_high;
  const pct = Math.max(0, Math.min(100, ((value - lo) / (hi - lo)) * 100));
  $f.style.width = pct + "%";

  const inRange = value >= s.normal_min && value <= s.normal_max;
  const isCrit  = value <= s.critical_low || value >= s.critical_high;

  $v.style.color = inRange ? "var(--low)" : isCrit ? "var(--critical)" : "var(--warning)";
  $f.style.background = inRange ? "var(--low)" : isCrit ? "var(--critical)" : "var(--warning)";
  $c.className = "sensor-gauge" + (isCrit ? " crit" : anomalous ? " anom" : "");
}

// ── Agent card helpers ───────────────────────────────────────────────────

function resetAgentCards() {
  [$a1Body, $a2Body, $a3Body, $a4Body].forEach(el => {
    el.innerHTML = `<span class="hint">waiting…</span>`;
  });
  $emBanner.classList.add("hidden");
  $pipelineState.textContent = "";
}

function setAgentWorking($body, label) {
  $body.innerHTML = `<span class="spinner"></span> <span class="hint">${label}</span>`;
}

// ── Socket events ─────────────────────────────────────────────────────────

socket.on("connect", () => {
  setStatus($connStatus, "socket: connected", "ok");
});
socket.on("disconnect", () => {
  setStatus($connStatus, "socket: disconnected", "error");
});

socket.on("agent_event", (evt) => {
  handleEvent(evt);
});

function handleEvent(evt) {
  switch (evt.event) {

    case "ready": {
      // Build sensor map
      for (const s of (evt.sensors || [])) {
        sensors[s.name] = s;
      }
      buildSensorGrid();
      setStatus($engineStatus, "engine: ready", "ok");

      const g = evt.gemini;
      setStatus($geminiStatus,
        g ? "gemini: on" : "gemini: offline (rule-based)",
        g ? "ok" : "warning");

      logEntry("ready", `Engine online · ${Object.keys(sensors).length} sensors · Gemini: ${g ? "YES" : "NO"}`);
      break;
    }

    case "reading": {
      updateGauge(evt.sensor, evt.value, true);
      $pipelineState.textContent = `— processing ${evt.sensor}`;
      setAgentWorking($a1Body, "detecting anomaly…");
      setAgentWorking($a2Body, "waiting…");
      setAgentWorking($a3Body, "waiting…");
      setAgentWorking($a4Body, "waiting…");
      $emBanner.classList.add("hidden");
      logEntry("reading", `${evt.sensor} → ${evt.value} ${evt.unit}  cause: "${evt.cause}"`);
      break;
    }

    case "agent1_anomaly": {
      $a1Body.innerHTML = `
        <div><strong>${evt.sensor.replace(/_/g, " ")}</strong></div>
        <div style="color:var(--warning);margin:4px 0">${evt.value} ${evt.unit}</div>
        <div style="margin-top:6px;color:var(--text)">${evt.description}</div>`;
      setAgentWorking($a2Body, "assessing severity…");
      logEntry("agent1", evt.description);
      break;
    }

    case "agent2_severity": {
      $a2Body.innerHTML = `
        <div>${sevBadge(evt.severity)}</div>
        <div style="margin-top:6px">${evt.reasoning}</div>`;
      setAgentWorking($a3Body, "attempt 1 of 3…");
      logEntry("agent2", `${evt.severity} — ${evt.reasoning}`);
      break;
    }

    case "agent3_attempt": {
      // Accumulate attempts
      let list = $a3Body.querySelector(".attempt-list");
      if (!list) {
        $a3Body.innerHTML = `<ul class="attempt-list"></ul>`;
        list = $a3Body.querySelector(".attempt-list");
      }
      const li = document.createElement("li");
      li.className = `attempt-item ${evt.success ? "success" : "fail"}`;
      li.innerHTML = `
        <div><strong>Attempt ${evt.attempt}/${evt.max}</strong>
          ${evt.success ? "✅" : "❌"}</div>
        <div>Action: ${evt.action}</div>
        <div>New reading: <strong>${evt.new_reading} ${evt.unit}</strong></div>`;
      list.appendChild(li);
      updateGauge(evt.sensor, evt.new_reading, !evt.success);
      if (evt.success) {
        setAgentWorking($a4Body, "composing alert…");
      }
      logEntry("agent3",
        `attempt ${evt.attempt}: ${evt.action} → ${evt.new_reading} ${evt.unit} ${evt.success ? "✓" : "✗"}`);
      break;
    }

    case "agent4_alert": {
      const lvl = evt.level;
      $a4Body.innerHTML = `
        <div class="${alertClass(lvl)}" style="font-weight:700;margin-bottom:4px">
          ${lvl}</div>
        <div>${evt.message}</div>
        ${evt.emergency ? `<div style="margin-top:8px;color:var(--critical);font-weight:700">${evt.emergency}</div>` : ""}`;

      if (evt.emergency) {
        $emBanner.classList.remove("hidden");
        $emSensor.textContent = `Sensor: ${evt.sensor}  ·  Severity: ${evt.severity}`;
        $emAction.textContent = evt.emergency;
      }
      logEntry("agent4", `[${lvl}] ${evt.message}`, alertClass(lvl));
      break;
    }

    case "done": {
      busy = false;
      $triggerBtn.disabled = false;
      $triggerNote.textContent = "";
      $pipelineState.textContent =
        `— ${evt.sensor} ${evt.resolved ? "✅ resolved" : "❌ unresolved"} in ${evt.attempts} attempt(s)`;

      // Normalize gauge back if resolved
      if (evt.resolved && sensors[evt.sensor]) {
        updateGauge(evt.sensor, sensors[evt.sensor].value, false);
      }
      logEntry("done",
        `${evt.sensor} — resolved: ${evt.resolved}, severity: ${evt.severity}`,
        evt.resolved ? "" : "alert-WARNING");
      break;
    }

    case "error": {
      logEntry("ERROR", evt.message, "alert-CRITICAL");
      busy = false;
      $triggerBtn.disabled = false;
      break;
    }

    default:
      logEntry(evt.event, JSON.stringify(evt));
  }
}

// ── UI interactions ───────────────────────────────────────────────────────

$intensityRange.addEventListener("input", () => {
  $intensityLabel.textContent = $intensityRange.value + "%";
});

// Quick cause chips
document.querySelectorAll(".chip").forEach(btn => {
  btn.addEventListener("click", () => {
    $causeInput.value = btn.dataset.cause;
  });
});

$triggerBtn.addEventListener("click", () => {
  if (busy) return;
  const sensor = $sensorSelect.value;
  const cause  = $causeInput.value.trim() || "unspecified fault";
  const dir    = document.querySelector('input[name="direction"]:checked').value;
  const intens = parseInt($intensityRange.value) / 100;

  if (!sensor) {
    $triggerNote.textContent = "Select a sensor first.";
    return;
  }

  busy = true;
  $triggerBtn.disabled = true;
  $triggerNote.textContent = "Running agent pipeline…";
  resetAgentCards();

  socket.emit("trigger", {
    sensor, cause, direction: dir, intensity: intens,
  });
});
