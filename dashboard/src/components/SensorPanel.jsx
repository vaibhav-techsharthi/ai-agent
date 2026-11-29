import styles from "./SensorPanel.module.css";

/**
 * SensorPanel — grid of live sensor gauges.
 * Each gauge shows name, live value, safe range, and a position bar.
 * Colors: green (normal), amber (out of range), red pulse (critical).
 */
export default function SensorPanel({ sensors, activeSensor }) {
  const list = Object.values(sensors);

  return (
    <section className={styles.panel}>
      <div className={styles.panelHead}>
        <h2>Live Sensors</h2>
        <span className={styles.count}>{list.length} channels</span>
      </div>

      <div className={styles.grid}>
        {list.map((s) => (
          <Gauge key={s.name} sensor={s} active={s.name === activeSensor} />
        ))}
        {list.length === 0 && (
          <div className={styles.empty}>waiting for engine…</div>
        )}
      </div>
    </section>
  );
}

function Gauge({ sensor, active }) {
  const { name, unit, value, normal_min, normal_max, critical_low, critical_high } = sensor;
  const inRange = value >= normal_min && value <= normal_max;
  const isCrit  = value <= critical_low || value >= critical_high;

  // position within [critical_low, critical_high]
  const pct = Math.max(
    2,
    Math.min(98, ((value - critical_low) / (critical_high - critical_low)) * 100)
  );

  const state = isCrit ? "crit" : inRange ? "ok" : "warn";

  return (
    <div
      className={`${styles.gauge} ${styles[`gauge-${state}`]} ${active ? styles.activeGauge : ""}`}
    >
      <div className={styles.gaugeName}>{formatName(name)}</div>
      <div className={styles.gaugeValueRow}>
        <span className={styles.gaugeValue}>{value.toFixed(1)}</span>
        <span className={styles.gaugeUnit}>{unit}</span>
      </div>
      <div className={styles.gaugeBar}>
        <div
          className={`${styles.gaugeFill} ${styles[`fill-${state}`]}`}
          style={{ left: `${pct}%` }}
        />
        <div
          className={styles.safeZone}
          style={{
            left: `${((normal_min - critical_low) / (critical_high - critical_low)) * 100}%`,
            width: `${((normal_max - normal_min) / (critical_high - critical_low)) * 100}%`,
          }}
        />
      </div>
      <div className={styles.gaugeRange}>
        safe {normal_min}–{normal_max}
      </div>
    </div>
  );
}

function formatName(name) {
  return name.replace(/_/g, " ");
}
