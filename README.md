# Aurex Process Industries · Unit 7 — Multi-Agent Sensor Monitoring System

A simulation where 10 industrial sensors (temperature, pressure, flow, vibration, pH, humidity, voltage) are monitored by a coordinated **four-agent pipeline** powered by the **Gemini API**, with a rule-based offline fallback.

## Architecture

```
        ┌──────────────── Sensors (10) ────────────────┐
        │  Temperature, Pressure, Flow, Vibration,    │
        │  pH, Humidity, Voltage                       │
        └──────────────────┬──────────────────────────┘
                           ▼
   ┌──── LOOP (Agents 1 → 2 → 3, up to 2 iterations) ────┐
   │                                                      │
   │  Agent 1 · AnomalyDetector                            │
   │    scans all readings, flags + describes anomalies   │
   │              ▼                                        │
   │  Agent 2 · SeverityAssessor                           │
   │    classifies LOW / WARNING / HIGH / CRITICAL         │
   │              ▼                                        │
   │  Agent 3 · Fixer (retries up to 3× per sensor)        │
   │    proposes + applies automated remediation           │
   │              ▼ (anomalies remain? → loop again)      │
   └──────────────────────────────────────────────────────┘
                           ▼
   Agent 4 · AlertAgent
     - operator alerts for every incident
     - CRITICAL unresolved → emergency actions
       (SCRAM, evacuation, grid isolation, ...)
```

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. (Optional) Add your Gemini API key to `.env`:
   ```
   GEMINI_API_KEY=AIza...your key...
   ```
   Get a free key at https://aistudio.google.com/apikey

   Without a key, the system runs in **offline rule-based mode** — fully functional, deterministic logic.

## Run

### React Dashboard (recommended)

**Terminal 1 — Node backend + Python engine:**
```
node server.js
```

**Terminal 2 — React dev server:**
```
cd dashboard
npm run dev
```

Then open **http://localhost:5173**

### CLI (original terminal mode)

```
python main.py               # continuous monitoring (Ctrl+C to stop)
python main.py --cycles 5    # exactly 5 cycles
python main.py --demo         # 3 fast demo cycles
```

## Agent Responsibilities

| Agent | Role | Gemini used for |
|-------|------|-----------------|
| 1 — AnomalyDetector | detect readings outside normal range | anomaly description |
| 2 — SeverityAssessor | LOW/WARNING/HIGH/CRITICAL classification | contextual severity reasoning |
| 3 — Fixer | automated remediation, retry loop (3×) | corrective action proposal |
| 4 — AlertAgent | operator alerts + emergency protocols | alert message drafting |

## Severity → Response Mapping

- **LOW** — monitor, no action
- **WARNING** — automated fix attempts; alert if unresolved
- **HIGH** — fix loop; CRITICAL alert + maintenance dispatch if unresolved
- **CRITICAL** — fix loop; if unresolved → emergency action (SCRAM, evacuation, containment) executed immediately

## Web Dashboard (Node.js)

```
npm start          # starts the dashboard at http://localhost:3000
```

The dashboard lets you:
1. **Pick any sensor** from a dropdown of all 10 plant sensors
2. **Type a cause** (or click a quick-cause chip: "cooling pump failure", "valve stuck open", etc.)
3. **Choose direction** — spike HIGH or drop LOW
4. **Set intensity** (0 → 100% — how far beyond the threshold the reading goes)
5. Click **Trigger Anomaly** and watch each agent card update live as the pipeline runs

The four agent cards animate in sequence, showing reasoning text from each agent. If a CRITICAL unresolved fault triggers an emergency action, a red pulsing emergency banner appears.

## Files

| File | Purpose |
|------|---------|
| `dashboard/` | React (Vite) frontend — professional dark UI |
| `dashboard/src/components/` | Header, StatsBar, TriggerPanel, SensorPanel, AgentPipeline, EmergencyBanner, EventLog |
| `dashboard/src/hooks/useAgentSocket.js` | Socket.io client + pipeline state management |
| `server.js` | Node.js/Express + Socket.io backend, spawns engine.py |
| `engine.py` | Headless JSON-lines agent engine |
| `main.py` | CLI entry point |
| `orchestrator.py` | CLI orchestrator |
| `agents.py` | Four agent implementations (used by CLI) |
| `sensors.py` | Sensor definitions (shared by CLI and engine) |
| `gemini_client.py` | Gemini API wrapper + offline fallback |
| `public/` | Legacy vanilla-JS dashboard (superseded by `dashboard/`) |


---

## Deploy to Railway

### Quick summary

1. **Push to GitHub** (`.env` is gitignored — secrets stay local)
2. **railway.app** → New Project → Deploy from GitHub repo
3. **Variables** tab → add `GEMINI_API_KEY=<your key>`
4. Railway auto-builds via `railway.json` + `nixpacks.toml` (Python 3.12 + Node 22)
5. **Settings → Networking → Generate Domain** → open your live URL

### What Railway runs

```
Build:  pip install -r requirements.txt
        npm install && cd dashboard && npm install
        cd dashboard && npm run build   (React → dashboard/dist)
Start:  node server.js                 (serves dist + spawns engine.py)
```

### Environment variables

| Variable | Value |
|---|---|
| `GEMINI_API_KEY` | your Gemini key (aistudio.google.com/apikey) |
| `GEMINI_MODEL` | optional, defaults to `gemini-2.0-flash` |
| `PORT` | injected automatically by Railway |
