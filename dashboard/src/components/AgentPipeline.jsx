import styles from "./AgentPipeline.module.css";

const SEV_COLOR = {
  LOW: "var(--green)",
  WARNING: "var(--yellow)",
  HIGH: "var(--orange)",
  CRITICAL: "var(--red)",
};

const ALERT_COLOR = {
  INFO: "var(--a1-color)",
  WARNING: "var(--yellow)",
  CRITICAL: "var(--red)",
};

/**
 * AgentPipeline — the four agent cards arranged in a horizontal pipeline
 * with connecting arrows and live data fed from the socket hook.
 */
export default function AgentPipeline({ pipeline, attempts }) {
  const { status, activeSensor, cause, agents } = pipeline;
  const { a1, a2, a3, a4 } = agents;

  const isRunning = status === "running";
  const done = status === "resolved" || status === "unresolved";

  return (
    <section className={styles.wrap}>
      <div className={styles.head}>
        <h2>Agent Pipeline</h2>
        {activeSensor && (
          <div className={styles.activeTag}>
            <span className={styles.activeDot} />
            {activeSensor.replace(/_/g, " ")}
            {cause && <span className={styles.activeCause}>· {cause}</span>}
          </div>
        )}
        {done && (
          <span
            className={`${styles.resultBadge} ${
              status === "resolved" ? styles.resolved : styles.unresolved
            }`}
          >
            {status === "resolved" ? "✓ Resolved" : "✗ Unresolved"}
          </span>
        )}
      </div>

      <div className={styles.pipeline}>
        {/* Agent 1 */}
        <AgentCard
          num={1}
          label="Anomaly Detector"
          colorVar="var(--a1-color)"
          active={isRunning && !a1}
          done={!!a1}
        >
          {a1 ? (
            <div className={styles.a1Content}>
              <div className={styles.reading}>
                <span className={styles.sensorValue}>{a1.value}</span>
                <span className={styles.sensorUnit}>{a1.unit}</span>
              </div>
              <p className={styles.desc}>{a1.description}</p>
            </div>
          ) : (
            <Idle active={isRunning} label="scanning sensors…" />
          )}
        </AgentCard>

        <Arrow active={!!a1} />

        {/* Agent 2 */}
        <AgentCard
          num={2}
          label="Severity Assessor"
          colorVar="var(--a2-color)"
          active={isRunning && !!a1 && !a2}
          done={!!a2}
        >
          {a2 ? (
            <div>
              <div className={styles.sevBadge} style={{ background: SEV_COLOR[a2.severity] + "22", color: SEV_COLOR[a2.severity], borderColor: SEV_COLOR[a2.severity] + "55" }}>
                {a2.severity}
              </div>
              <p className={styles.reasoning}>{a2.reasoning}</p>
            </div>
          ) : (
            <Idle active={isRunning && !!a1} label="assessing severity…" />
          )}
        </AgentCard>

        <Arrow active={!!a2} />

        {/* Agent 3 */}
        <AgentCard
          num={3}
          label="Fixer Agent"
          colorVar="var(--a3-color)"
          tag="loop ×3"
          active={isRunning && !!a2 && !a3}
          done={!!a3}
        >
          {attempts.length > 0 ? (
            <div className={styles.attemptList}>
              {attempts.map((att, i) => (
                <div
                  key={i}
                  className={`${styles.attempt} ${att.success ? styles.attOk : styles.attFail}`}
                >
                  <span className={styles.attNum}>{att.attempt}/{att.max}</span>
                  <span className={att.success ? styles.attTick : styles.attCross}>
                    {att.success ? "✓" : "✗"}
                  </span>
                  <div className={styles.attBody}>
                    <div className={styles.attAction}>{att.action}</div>
                    <div className={styles.attReading}>
                      → {att.new_reading} {att.unit}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <Idle active={isRunning && !!a2} label="applying fix…" />
          )}
        </AgentCard>

        <Arrow active={!!a3} />

        {/* Agent 4 */}
        <AgentCard
          num={4}
          label="Alert Agent"
          colorVar="var(--a4-color)"
          active={isRunning && !!a3 && !a4}
          done={!!a4}
        >
          {a4 ? (
            <div>
              <div
                className={styles.alertLevel}
                style={{
                  color: ALERT_COLOR[a4.level],
                  borderColor: ALERT_COLOR[a4.level] + "55",
                  background: ALERT_COLOR[a4.level] + "15",
                }}
              >
                {a4.level}
              </div>
              <p className={styles.alertMsg}>{a4.message}</p>
              {a4.emergency && (
                <div className={styles.emergencyInline}>{a4.emergency}</div>
              )}
            </div>
          ) : (
            <Idle active={isRunning && !!a3} label="composing alert…" />
          )}
        </AgentCard>
      </div>
    </section>
  );
}

function AgentCard({ num, label, colorVar, tag, active, done, children }) {
  return (
    <div className={`${styles.card} ${active ? styles.cardActive : ""} ${done ? styles.cardDone : ""}`}
      style={{ "--agent-color": colorVar }}>
      <div className={styles.cardHead}>
        <span className={styles.agentNum} style={{ color: colorVar }}>
          {active && <span className={styles.cardSpinner} />}
          {!active && `${num}`}
        </span>
        <div>
          <div className={styles.agentLabel} style={{ color: colorVar }}>{label}</div>
          {tag && <div className={styles.agentTag}>{tag}</div>}
        </div>
      </div>
      <div className={styles.cardBody}>{children}</div>
    </div>
  );
}

function Arrow({ active }) {
  return (
    <div className={`${styles.arrow} ${active ? styles.arrowActive : ""}`}>
      <div className={styles.arrowLine} />
      <div className={styles.arrowHead}>▶</div>
    </div>
  );
}

function Idle({ active, label }) {
  if (!active) return <span className={styles.idle}>waiting…</span>;
  return (
    <span className={styles.working}>
      <span className={styles.workDot} />{label}
    </span>
  );
}
