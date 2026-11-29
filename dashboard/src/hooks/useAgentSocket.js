import { useEffect, useRef, useState, useCallback } from "react";
import { io } from "socket.io-client";

/**
 * useAgentSocket — connects to the Node backend, manages the agent
 * pipeline state, and exposes a trigger() function.
 *
 * Event flow (from engine.py via server.js):
 *   ready → reading → agent1_anomaly → agent2_severity →
 *   agent3_attempt (×N) → agent4_alert → done
 */
export function useAgentSocket() {
  const socketRef = useRef(null);
  const [connected, setConnected] = useState(false);
  const [engineReady, setEngineReady] = useState(false);
  const [gemini, setGemini] = useState(null);
  const [sensors, setSensors] = useState({});
  const [pipeline, setPipeline] = useState({
    status: "idle", // idle | running | resolved | unresolved
    activeSensor: null,
    cause: null,
    agents: {
      a1: null, a2: null, a3: null, a4: null,
    },
  });
  const [attempts, setAttempts] = useState([]);
  const [emergency, setEmergency] = useState(null);
  const [log, setLog] = useState([]);
  const [stats, setStats] = useState({
    incidents: 0, resolved: 0, unresolved: 0, emergencies: 0,
  });

  const addLog = useCallback((type, msg, level = "info") => {
    setLog((prev) => [
      { id: `${Date.now()}-${Math.random()}`, ts: new Date(), type, msg, level },
      ...prev,
    ].slice(0, 200));
  }, []);

  useEffect(() => {
    const socket = io({ transports: ["websocket", "polling"] });
    socketRef.current = socket;

    socket.on("connect", () => {
      setConnected(true);
      addLog("system", "Connected to monitoring server");
    });

    socket.on("disconnect", () => {
      setConnected(false);
      setEngineReady(false);
      addLog("system", "Disconnected from server", "warn");
    });

    socket.on("agent_event", (evt) => {
      switch (evt.event) {
        case "ready": {
          const map = {};
          for (const s of evt.sensors || []) map[s.name] = s;
          setSensors(map);
          setEngineReady(true);
          setGemini(evt.gemini);
          addLog("system",
            `Engine online · ${Object.keys(map).length} sensors · Gemini ${evt.gemini ? "connected" : "offline"}`);
          break;
        }

        case "reading": {
          setSensors((prev) => ({
            ...prev,
            [evt.sensor]: { ...prev[evt.sensor], value: evt.value },
          }));
          setPipeline({
            status: "running",
            activeSensor: evt.sensor,
            cause: evt.cause,
            agents: { a1: null, a2: null, a3: null, a4: null },
          });
          setAttempts([]);
          setEmergency(null);
          setStats((s) => ({ ...s, incidents: s.incidents + 1 }));
          addLog("sensor",
            `${evt.sensor} reading ${evt.value} ${evt.unit} — cause: "${evt.cause}"`, "warn");
          break;
        }

        case "agent1_anomaly": {
          setPipeline((p) => ({
            ...p,
            agents: { ...p.agents, a1: evt },
          }));
          addLog("agent-1", evt.description);
          break;
        }

        case "agent2_severity": {
          setPipeline((p) => ({
            ...p,
            agents: { ...p.agents, a2: evt },
          }));
          addLog("agent-2", `${evt.severity} — ${evt.reasoning}`,
            evt.severity === "CRITICAL" || evt.severity === "HIGH" ? "critical" : "warn");
          break;
        }

        case "agent3_attempt": {
          setAttempts((prev) => [...prev, evt]);
          setSensors((prev) => ({
            ...prev,
            [evt.sensor]: { ...prev[evt.sensor], value: evt.new_reading },
          }));
          setPipeline((p) => ({
            ...p,
            agents: { ...p.agents, a3: evt },
          }));
          addLog("agent-3",
            `attempt ${evt.attempt}/${evt.max}: ${evt.action} → ${evt.new_reading} ${evt.unit} ${evt.success ? "✓" : "✗"}`,
            evt.success ? "ok" : "warn");
          break;
        }

        case "agent4_alert": {
          setPipeline((p) => ({
            ...p,
            agents: { ...p.agents, a4: evt },
          }));
          if (evt.emergency) {
            setEmergency(evt);
            setStats((s) => ({ ...s, emergencies: s.emergencies + 1 }));
            addLog("agent-4", `EMERGENCY: ${evt.emergency}`, "critical");
          } else {
            addLog("agent-4", `[${evt.level}] ${evt.message}`,
              evt.level === "CRITICAL" ? "critical" : evt.level === "WARNING" ? "warn" : "ok");
          }
          break;
        }

        case "done": {
          setPipeline((p) => ({
            ...p,
            status: evt.resolved ? "resolved" : "unresolved",
          }));
          setStats((s) => ({
            ...s,
            resolved:   s.resolved   + (evt.resolved   ? 1 : 0),
            unresolved: s.unresolved + (evt.resolved ? 0 : 1),
          }));
          addLog("done",
            `${evt.sensor} ${evt.resolved ? "resolved" : "UNRESOLVED"} in ${evt.attempts} attempt(s) [${evt.severity}]`,
            evt.resolved ? "ok" : "critical");
          break;
        }

        case "error": {
          addLog("error", evt.message, "critical");
          setPipeline((p) => ({ ...p, status: "idle" }));
          break;
        }

        default:
          break;
      }
    });

    return () => {
      socket.disconnect();
    };
  }, [addLog]);

  const trigger = useCallback((payload) => {
    if (socketRef.current && pipeline.status !== "running") {
      socketRef.current.emit("trigger", payload);
    }
  }, [pipeline.status]);

  return {
    connected, engineReady, gemini, sensors, pipeline, attempts,
    emergency, log, stats, trigger,
  };
}
