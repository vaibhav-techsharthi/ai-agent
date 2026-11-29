import styles from "./StatsBar.module.css";

/**
 * StatsBar — four KPI tiles shown beneath the header.
 */
export default function StatsBar({ stats }) {
  const { incidents, resolved, unresolved, emergencies } = stats;

  return (
    <div className={styles.bar}>
      <Tile label="Total Incidents" value={incidents} color="blue" icon="⚡" />
      <Tile label="Resolved"        value={resolved}  color="green" icon="✓" />
      <Tile label="Unresolved"      value={unresolved} color="orange" icon="⚠" />
      <Tile label="Emergency Actions" value={emergencies} color="red" icon="🚨" />
    </div>
  );
}

function Tile({ label, value, color, icon }) {
  return (
    <div className={`${styles.tile} ${styles[`tile-${color}`]}`}>
      <div className={styles.tileIcon}>{icon}</div>
      <div>
        <div className={styles.tileValue}>{value}</div>
        <div className={styles.tileLabel}>{label}</div>
      </div>
    </div>
  );
}
