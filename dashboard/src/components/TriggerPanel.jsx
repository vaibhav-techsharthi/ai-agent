import { useState } from "react";
import styles from "./TriggerPanel.module.css";

const QUICK_CAUSES = [
  "cooling pump failure",
  "valve stuck open",
  "bearing wear on motor",
  "chemical leakage",
  "power grid fluctuation",
  "external fire near unit",
  "blocked inlet filter",
  "controller sensor drift",
];

/**
 * TriggerPanel — the manual incident console.
 * Lets the operator pick a sensor, describe a cause, set deviation
 * direction & intensity, and fire the anomaly.
 */
export default function TriggerPanel({ sensors, onTrigger, busy, gemini }) {
  const [sensor, setSensor] = useState("");
  const [cause, setCause] = useState("");
  const [direction, setDirection] = useState("high");
  const [intensity, setIntensity] = useState(50);

  const sensorNames = Object.keys(sensors);

  const submit = (e) => {
    e && e.preventDefault();
    if (!sensor && sensorNames.length) setSensor(sensorNames[0]);
    const target = sensor || sensorNames[0];
    if (!target) return;
    onTrigger({
      sensor: target,
      cause: cause.trim() || "unspecified fault",
      direction,
      intensity: intensity / 100,
    });
  };

  return (
    <form className={styles.panel} onSubmit={submit}>
      <div className={styles.head}>
        <h2>Simulate Incident</h2>
        <span className={styles.mode}>
          {gemini ? "🤖 Gemini mode" : "⚙ Rule-based mode"}
        </span>
      </div>

      {/* Sensor */}
      <div className={styles.field}>
        <label>Sensor Channel</label>
        <select
          value={sensor}
          onChange={(e) => setSensor(e.target.value)}
          className={styles.select}
        >
          <option value="" disabled>
            Select a sensor…
          </option>
          {sensorNames.map((n) => (
            <option key={n} value={n}>
              {n.replace(/_/g, " ")}
            </option>
          ))}
        </select>
      </div>

      {/* Cause */}
      <div className={styles.field}>
        <label>
          Reported Cause
          <span className={styles.sub}> — what the operator suspects</span>
        </label>
        <input
          type="text"
          value={cause}
          onChange={(e) => setCause(e.target.value)}
          placeholder="e.g. cooling pump seal failure"
          className={styles.input}
          maxLength={120}
        />
        <div className={styles.chips}>
          {QUICK_CAUSES.map((c) => (
            <button
              key={c}
              type="button"
              className={`${styles.chip} ${cause === c ? styles.chipActive : ""}`}
              onClick={() => setCause(c)}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      {/* Direction */}
      <div className={styles.field}>
        <label>Deviation</label>
        <div className={styles.directionRow}>
          <button
            type="button"
            className={`${styles.dirBtn} ${direction === "high" ? styles.dirHigh : ""}`}
            onClick={() => setDirection("high")}
          >
            <span className={styles.dirArrow}>▲</span> Spike High
          </button>
          <button
            type="button"
            className={`${styles.dirBtn} ${direction === "low" ? styles.dirLow : ""}`}
            onClick={() => setDirection("low")}
          >
            <span className={styles.dirArrow}>▼</span> Drop Low
          </button>
        </div>
      </div>

      {/* Intensity */}
      <div className={styles.field}>
        <div className={styles.intensityHead}>
          <label>Intensity</label>
          <span className={styles.intensityValue}>{intensity}%</span>
        </div>
        <input
          type="range"
          min="0"
          max="100"
          value={intensity}
          onChange={(e) => setIntensity(+e.target.value)}
          className={styles.range}
        />
        <div className={styles.intensityScale}>
          <span>mild</span>
          <span>severe</span>
        </div>
      </div>

      <button
        type="submit"
        className={styles.triggerBtn}
        disabled={busy || !sensorNames.length}
      >
        {busy ? (
          <>
            <span className={styles.spinner} /> Pipeline running…
          </>
        ) : (
          <>⚡ Trigger Anomaly</>
        )}
      </button>
    </form>
  );
}
