import { useAgentSocket } from "./hooks/useAgentSocket";
import Header from "./components/Header";
import StatsBar from "./components/StatsBar";
import TriggerPanel from "./components/TriggerPanel";
import SensorPanel from "./components/SensorPanel";
import AgentPipeline from "./components/AgentPipeline";
import EmergencyBanner from "./components/EmergencyBanner";
import EventLog from "./components/EventLog";
import styles from "./App.module.css";

export default function App() {
  const {
    connected, engineReady, gemini, sensors, pipeline, attempts,
    emergency, log, stats, trigger,
  } = useAgentSocket();

  const busy = pipeline.status === "running";

  return (
    <div className={styles.app}>
      <Header connected={connected} engineReady={engineReady} gemini={gemini} />

      <main className={styles.main}>
        <StatsBar stats={stats} />

        <div className={styles.contentRow}>
          {/* Left: trigger console */}
          <div className={styles.left}>
            <TriggerPanel
              sensors={sensors}
              onTrigger={trigger}
              busy={busy}
              gemini={gemini}
            />
          </div>

          {/* Right: live sensor grid + agent pipeline */}
          <div className={styles.right}>
            <SensorPanel
              sensors={sensors}
              activeSensor={busy ? pipeline.activeSensor : null}
            />
            <AgentPipeline pipeline={pipeline} attempts={attempts} />
            <EmergencyBanner emergency={emergency} />
          </div>
        </div>

        <EventLog log={log} />
      </main>

      <footer className={styles.footer}>
        Aurex Process Industries · Unit 7 — Multi-Agent Monitoring &amp; Incident Response
      </footer>
    </div>
  );
}
