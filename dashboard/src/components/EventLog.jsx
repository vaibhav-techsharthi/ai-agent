import styles from "./EventLog.module.css";

const TYPE_COLOR = {
  system:   "var(--text3)",
  sensor:   "var(--yellow)",
  "agent-1": "var(--a1-color)",
  "agent-2": "var(--a2-color)",
  "agent-3": "var(--a3-color)",
  "agent-4": "var(--a4-color)",
  done:     "var(--green)",
  error:    "var(--red)",
};

const LEVEL_COLOR = {
  ok:       "var(--green)",
  warn:     "var(--yellow)",
  critical: "var(--red)",
  info:     "var(--text2)",
};

/**
 * EventLog — real-time scrollable event feed, monospace,
 * color-coded by agent and severity.
 */
export default function EventLog({ log }) {
  return (
    <section className={styles.wrap}>
      <div className={styles.head}>
        <h2>Event Log</h2>
        <span className={styles.count}>{log.length} entries</span>
      </div>
      <div className={styles.log}>
        {log.length === 0 && (
          <div className={styles.empty}>waiting for events…</div>
        )}
        {log.map((entry) => (
          <div key={entry.id} className={styles.entry}>
            <span className={styles.ts}>
              {entry.ts.toTimeString().slice(0, 8)}
            </span>
            <span
              className={styles.type}
              style={{ color: TYPE_COLOR[entry.type] || "var(--text3)" }}
            >
              {entry.type.padEnd(9)}
            </span>
            <span
              className={styles.msg}
              style={{ color: LEVEL_COLOR[entry.level] || LEVEL_COLOR.info }}
            >
              {entry.msg}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
