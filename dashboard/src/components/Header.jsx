import styles from "./Header.module.css";

import { useState, useEffect } from "react";

const PLANT_NAME = "Aurex Process Industries";
const UNIT = "Unit 7 · Monitoring Suite";

export default function Header({ connected, engineReady, gemini }) {
  return (
    <header className={styles.header}>
      <div className={styles.left}>
        <div className={styles.logo}>
          <div className={styles.logoIcon}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
          </div>
          <div>
            <div className={styles.plant}>{PLANT_NAME}</div>
            <div className={styles.unit}>{UNIT}</div>
          </div>
        </div>
      </div>

      <div className={styles.pills}>
        <Pill
          label="Server"
          value={connected ? "Connected" : "Disconnected"}
          state={connected ? "ok" : "error"}
        />
        <Pill
          label="Engine"
          value={engineReady ? "Online" : "Starting…"}
          state={engineReady ? "ok" : "warn"}
        />
        <Pill
          label="Gemini AI"
          value={gemini === null ? "—" : gemini ? "Active" : "Offline"}
          state={gemini === null ? "muted" : gemini ? "ok" : "warn"}
        />
        <div className={styles.clock}>
          <ClockDisplay />
        </div>
      </div>
    </header>
  );
}

function Pill({ label, value, state }) {
  return (
    <div className={`${styles.pill} ${styles[`pill-${state}`]}`}>
      <span className={styles.pillDot} />
      <span className={styles.pillLabel}>{label}</span>
      <span className={styles.pillValue}>{value}</span>
    </div>
  );
}

function ClockDisplay() {
  const [time, setTime] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <span>
      {time.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
    </span>
  );
}
