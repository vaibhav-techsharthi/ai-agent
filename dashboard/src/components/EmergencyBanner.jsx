import styles from "./EmergencyBanner.module.css";

/**
 * EmergencyBanner — full-width critical alert that animates in
 * when Agent 4 fires an emergency action on an unresolved CRITICAL fault.
 */
export default function EmergencyBanner({ emergency }) {
  if (!emergency) return null;

  return (
    <div className={styles.banner}>
      <div className={styles.left}>
        <div className={styles.icon}>🚨</div>
        <div>
          <div className={styles.title}>Emergency Action Executed</div>
          <div className={styles.sensor}>
            Sensor: <strong>{emergency.sensor?.replace(/_/g, " ")}</strong>
            &nbsp;·&nbsp;Severity: <strong>{emergency.severity}</strong>
          </div>
        </div>
      </div>
      <div className={styles.right}>
        <div className={styles.action}>{emergency.emergency}</div>
        <div className={styles.meta}>
          Safety officer notified via SMS + PA system · Incident ID logged for post-event review
        </div>
      </div>
    </div>
  );
}
