/**
 * server.js — Express + Socket.io bridge between the browser and the Python engine.
 *
 * The Python engine (engine.py) runs as a persistent child process.
 * stdin  → JSON commands from the server
 * stdout → JSON events streamed back to the browser via Socket.io
 */

const express = require("express");
const http = require("http");
const path = require("path");
const { Server } = require("socket.io");
const { spawn } = require("child_process");
const readline = require("readline");

// ── App setup ─────────────────────────────────────────────────────────────
const app = express();
const server = http.createServer(app);
const io = new Server(server);

// Serve the built React app if it exists, else the legacy static dashboard.
const reactDist = path.join(__dirname, "dashboard", "dist");
const legacyPublic = path.join(__dirname, "public");
const fs = require("fs");

const staticRoot = fs.existsSync(path.join(reactDist, "index.html"))
  ? reactDist
  : legacyPublic;

app.use(express.static(staticRoot));
app.get("*", (_req, res) => {
  res.sendFile(path.join(staticRoot, "index.html"));
});

// ── Python engine ──────────────────────────────────────────────────────────
let pyEngine = null;
let rl = null;
let engineReady = false;
const eventBuffer = [];          // buffer events until a socket connects
let cachedSensors = [];          // last known sensor list
let geminiAvailable = false;

function startEngine() {
  console.log("[server] Starting Python engine...");

  // Linux/Railway uses python3; Windows may only have python
  const pythonBin = process.platform === "win32" ? "python" : "python3";
  pyEngine = spawn(pythonBin, ["engine.py"], {
    cwd: __dirname,
    stdio: ["pipe", "pipe", "pipe"],
  });

  rl = readline.createInterface({ input: pyEngine.stdout });

  rl.on("line", (line) => {
    if (!line.trim()) return;
    let evt;
    try {
      evt = JSON.parse(line);
    } catch {
      console.error("[engine parse error]", line);
      return;
    }

    if (evt.event === "ready") {
      engineReady = true;
      cachedSensors = evt.sensors || [];
      geminiAvailable = evt.gemini || false;
      console.log(
        `[server] Engine ready. ${cachedSensors.length} sensors. Gemini: ${geminiAvailable}`
      );
    }

    // forward to all connected sockets
    io.emit("agent_event", evt);
  });

  pyEngine.stderr.on("data", (d) => {
    const text = d.toString().trim();
    if (text) console.error("[engine stderr]", text);
  });

  pyEngine.on("close", (code) => {
    console.warn(`[server] Python engine exited (code ${code}). Restarting in 2s…`);
    engineReady = false;
    setTimeout(startEngine, 2000);
  });
}

function sendToEngine(obj) {
  if (pyEngine && pyEngine.stdin.writable) {
    pyEngine.stdin.write(JSON.stringify(obj) + "\n");
  } else {
    console.warn("[server] Engine not ready, dropping command");
  }
}

startEngine();

// ── Socket.io ──────────────────────────────────────────────────────────────
io.on("connection", (socket) => {
  console.log("[server] Browser connected:", socket.id);

  // Send current state to the new client immediately
  socket.emit("agent_event", {
    event: "ready",
    sensors: cachedSensors,
    gemini: geminiAvailable,
  });

  socket.on("trigger", (data) => {
    console.log("[server] trigger →", data);
    sendToEngine({ type: "trigger", ...data });
  });

  socket.on("list_sensors", () => {
    sendToEngine({ type: "list" });
  });

  socket.on("disconnect", () => {
    console.log("[server] Browser disconnected:", socket.id);
  });
});

// ── Start ──────────────────────────────────────────────────────────────────
const PORT = process.env.PORT || 3000;
server.listen(PORT, () => {
  console.log(`[server] Dashboard → http://localhost:${PORT}`);
});
