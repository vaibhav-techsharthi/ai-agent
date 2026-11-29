"""
engine.py — Headless JSON-lines engine for the multi-agent pipeline.

Protocol (stdin, one JSON object per line):
    {"type": "trigger", "sensor": "Temperature_Reactor_1",
     "direction": "high"|"low", "intensity": 0.0..1.0,
     "cause": "cooling pump failure"}

Protocol (stdout, one JSON object per line):
    {"event": "reading",       "sensor": ..., "value": ..., "unit": ..., "range": [lo, hi]}
    {"event": "agent1_anomaly","sensor": ..., "description": ...}
    {"event": "agent2_severity","sensor": ..., "severity": ..., "reasoning": ...}
    {"event": "agent3_attempt","sensor": ..., "attempt": n, "max": 3,
     "action": ..., "success": bool, "new_reading": ...}
    {"event": "agent4_alert",  "sensor": ..., "level": ..., "message": ...,
     "emergency": ..., "resolved": bool}
    {"event": "done",         "sensor": ..., "resolved": bool}
    {"event": "error",        "message": ...}
"""

import sys
import json
import random
from typing import Optional

from sensors import Sensor, create_xyz_plant_sensors
from gemini_client import ask_gemini, ask_gemini_json, gemini_available

MAX_RETRIES = 3

SENSORS: dict[str, Sensor] = {s.name: s for s in create_xyz_plant_sensors()}


def emit(obj: dict):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


# ──────────────────────────────────────────────
# Injection: apply the manual reading + cause
# ──────────────────────────────────────────────

def inject_reading(sensor: Sensor, direction: str, intensity: float):
    span = sensor.normal_max - sensor.normal_min
    mid = (sensor.normal_max + sensor.normal_min) / 2

    if direction == "high":
        # from just above normal_max to beyond critical_high
        target = sensor.normal_max + intensity * (sensor.critical_high * 1.05 - sensor.normal_max)
    else:
        target = sensor.normal_min - intensity * (sensor.normal_min - sensor.critical_low * 0.5)
        if target < 0:
            target = max(0.0, sensor.normal_min - intensity * span)

    sensor.current_value = round(target, 2)
    return sensor.current_value


# ──────────────────────────────────────────────
# Agent 1 — Detection
# ──────────────────────────────────────────────

AGENT1_SYSTEM = (
    "You are Agent 1 — AnomalyDetector for Aurex Process Industries Unit 7. "
    "A sensor produced an anomalous reading and the operator supplied a suspected cause. "
    "Write ONE concise sentence (max 30 words) describing the anomaly and how the cause explains it. "
    "Reply with JSON only: {\"description\": \"...\"}"
)

def agent1(sensor: Sensor, cause: str) -> str:
    if gemini_available():
        prompt = (
            f"Sensor: {sensor.name}\n"
            f"Reading: {sensor.current_value} {sensor.unit}\n"
            f"Normal range: [{sensor.normal_min} – {sensor.normal_max}] {sensor.unit}\n"
            f"Critical thresholds: low={sensor.critical_low}, high={sensor.critical_high}\n"
            f"Operator-suspected cause: {cause}\n"
            "Describe the anomaly."
        )
        data = ask_gemini_json(prompt, AGENT1_SYSTEM)
        if data.get("description"):
            return data["description"]

    v = sensor.current_value
    direction = "above" if v > sensor.normal_max else "below"
    sev = "beyond critical" if (v >= sensor.critical_high or v <= sensor.critical_low) else "outside"
    return (
        f"{sensor.name} reads {v} {sensor.unit}, {direction} the normal range "
        f"[{sensor.normal_min}–{sensor.normal_max}] and {sev} safe limits. "
        f"Reported cause: {cause}."
    )


# ──────────────────────────────────────────────
# Agent 2 — Severity
# ──────────────────────────────────────────────

AGENT2_SYSTEM = (
    "You are Agent 2 — SeverityAssessor for Aurex Process Industries Unit 7. "
    "Classify the severity of the described sensor anomaly as LOW, WARNING, HIGH, or CRITICAL. "
    "CRITICAL = immediate danger to equipment or personnel. HIGH = significant damage risk. "
    "WARNING = degraded performance. LOW = minor deviation. "
    "Factor in the reported cause (a serious cause raises severity). "
    "Reply with JSON only: {\"severity\": \"<LEVEL>\", \"reasoning\": \"<one sentence>\"}"
)

def agent2(sensor: Sensor, description: str, cause: str) -> tuple[str, str]:
    if gemini_available():
        prompt = (
            f"Sensor: {sensor.name}\n"
            f"Reading: {sensor.current_value} {sensor.unit}\n"
            f"Normal range: [{sensor.normal_min} – {sensor.normal_max}]\n"
            f"Critical thresholds: low={sensor.critical_low}, high={sensor.critical_high}\n"
            f"Anomaly: {description}\n"
            f"Reported cause: {cause}\n"
            "Classify severity."
        )
        data = ask_gemini_json(prompt, AGENT2_SYSTEM)
        sev = (data.get("severity") or "").upper().strip()
        if sev in ("LOW", "WARNING", "HIGH", "CRITICAL") and data.get("reasoning"):
            return sev, data["reasoning"]

    v = sensor.current_value
    if v <= sensor.critical_low or v >= sensor.critical_high:
        return "CRITICAL", (
            f"Reading {v} {sensor.unit} has crossed a critical threshold "
            f"({sensor.critical_low}/{sensor.critical_high})."
        )
    range_span = sensor.normal_max - sensor.normal_min
    deviation = abs(v - (sensor.normal_max if v > sensor.normal_max else sensor.normal_min))
    pct = deviation / range_span * 100
    serious_cause = any(w in cause.lower() for w in
                        ("fail", "leak", "fire", "break", "burst", "rupture", "explos", "short", "crack"))
    if pct > 20 or serious_cause:
        return "HIGH", (
            f"Deviation of {pct:.1f}% beyond normal range"
            + (" and a serious reported cause." if serious_cause else ".")
        )
    return "WARNING", f"Moderate deviation of {pct:.1f}% beyond normal range."


# ──────────────────────────────────────────────
# Agent 3 — Fixer (retry loop)
# ──────────────────────────────────────────────

AGENT3_SYSTEM = (
    "You are Agent 3 — FixerAgent for Aurex Process Industries Unit 7. "
    "Given the sensor anomaly, its severity, the reported cause, and the attempt number, "
    "suggest ONE concrete automated remediation action (e.g. 'reduce coolant valve by 15%', "
    "'engage backup pressure relief valve'). Escalate the action on later attempts. "
    "Reply with JSON only: {\"action\": \"...\", \"expected_effect\": \"...\"}"
)

def agent3_action(sensor: Sensor, severity: str, cause: str, attempt: int) -> str:
    if gemini_available():
        prompt = (
            f"Sensor: {sensor.name}\n"
            f"Reading: {sensor.current_value} {sensor.unit}\n"
            f"Normal range: [{sensor.normal_min} – {sensor.normal_max}]\n"
            f"Severity: {severity}\n"
            f"Reported cause: {cause}\n"
            f"Attempt: {attempt} of {MAX_RETRIES}\n"
            "Propose the corrective action."
        )
        data = ask_gemini_json(prompt, AGENT3_SYSTEM)
        if data.get("action"):
            return data["action"]

    return rule_action(sensor, severity, cause, attempt)


def rule_action(sensor: Sensor, severity: str, cause: str, attempt: int) -> str:
    v = sensor.current_value
    too_high = v > sensor.normal_max
    name = sensor.name.lower()

    if any(k in name for k in ("temperature", "reactor")):
        actions = (["Reduce heater power by 20%", "Open cooling valve fully",
                    "Trigger emergency coolant flush"] if too_high else
                  ["Increase heater power by 15%", "Close cooling valve partially",
                   "Switch to backup heater"])
    elif "pressure" in name:
        actions = (["Open pressure relief valve 25%", "Engage secondary relief valve",
                   "Emergency depressurisation initiated"] if too_high else
                  ["Increase pump pressure by 10%", "Close pressure bypass valve",
                   "Start secondary pressure pump"])
    elif "flow" in name:
        actions = (["Throttle pump to 70% capacity", "Reduce inlet valve aperture by 30%",
                   "Engage flow bypass circuit"] if too_high else
                  ["Open inlet valve 20% more", "Increase pump speed to 110%",
                   "Open secondary inlet line"])
    elif "vibration" in name:
        return ["Reduce motor RPM by 15%", "Engage vibration dampeners",
                "Shut down motor for inspection"][min(attempt - 1, 2)]
    elif "ph" in name:
        return (["Add neutralising agent (base) 0.5L", "Increase neutralisation agent flow",
                 "Flush tank with buffer solution"] if too_high else
                ["Add acidic buffer 0.3L", "Increase acid dosing pump rate",
                 "Drain and refill with calibrated solution"])
    elif "humid" in name:
        return (["Activate dehumidifier", "Increase ventilation fan speed",
                 "Open exhaust dampers"] if too_high else
                ["Activate humidifier", "Reduce exhaust fan speed",
                 "Close fresh-air dampers"])
    elif "volt" in name:
        return (["Switch to voltage regulator mode", "Engage UPS load shedding",
                 "Isolate non-critical loads"] if too_high else
                ["Check and re-engage power supply", "Switch to alternative power feed",
                 "Reset main circuit breaker"])
    else:
        return f"{'Reduce' if too_high else 'Increase'} {sensor.name} (step {attempt})"

    # If cause mentions a broken component, escalate faster
    if any(w in cause.lower() for w in ("fail", "break", "leak", "burst", "short")):
        idx = min(attempt, len(actions) - 1)
    else:
        idx = min(attempt - 1, len(actions) - 1)
    return actions[idx]


def apply_fix(sensor: Sensor, severity: str, attempt: int) -> tuple[bool, float]:
    base = {"LOW": 0.90, "WARNING": 0.70, "HIGH": 0.50, "CRITICAL": 0.30}.get(severity, 0.5)
    prob = min(0.95, base + (attempt - 1) * 0.15)
    span = sensor.normal_max - sensor.normal_min
    if random.random() < prob:
        new_val = round(random.uniform(
            sensor.normal_min + 0.05 * span,
            sensor.normal_max - 0.05 * span), 2)
        sensor.current_value = new_val
        return True, new_val
    v = sensor.current_value
    if v > sensor.normal_max:
        new_val = round(v * random.uniform(0.80, 0.95), 2)
    else:
        new_val = round(max(sensor.critical_low * 0.5, v * random.uniform(1.05, 1.20)), 2)
    sensor.current_value = new_val
    return False, new_val


# ──────────────────────────────────────────────
# Agent 4 — Alerts
# ──────────────────────────────────────────────

AGENT4_SYSTEM = (
    "You are Agent 4 — AlertAgent for Aurex Process Industries Unit 7. "
    "Write a concise operator alert (2–3 sentences) for the sensor incident, "
    "factoring in the reported cause and whether automated fixes resolved it. "
    "Reply with JSON only: {\"level\": \"INFO|WARNING|CRITICAL\", "
    "\"message\": \"...\", \"emergency\": \"<if CRITICAL: emergency step, else ''>\"}"
)

EMERGENCY_PROTOCOLS = {
    "temperature": "EMERGENCY: Initiating reactor SCRAM and activating fire suppression.",
    "pressure":    "EMERGENCY: Triggering pressure vessel blowdown and evacuating zone.",
    "flow":        "EMERGENCY: Closing all isolation valves and stopping primary pump.",
    "vibration":   "EMERGENCY: Emergency stop of machinery; locking out energy sources.",
    "ph":          "EMERGENCY: Stopping chemical feed; activating spill containment.",
    "humid":       "EMERGENCY: Activating fire suppression system; evacuating area.",
    "voltage":     "EMERGENCY: Grid isolation initiated; switching to backup power grid.",
}

def agent4(sensor: Sensor, severity: str, cause: str, resolved: bool, attempts: int, last_reading: float):
    if gemini_available():
        prompt = (
            f"Sensor: {sensor.name}\n"
            f"Severity: {severity}\n"
            f"Reported cause: {cause}\n"
            f"Resolved by automated fixes: {resolved}\n"
            f"Fix attempts: {attempts}\n"
            f"Last reading: {last_reading} {sensor.unit}\n"
            "Compose the operator alert."
        )
        data = ask_gemini_json(prompt, AGENT4_SYSTEM)
        lvl = (data.get("level") or "").upper()
        if lvl in ("INFO", "WARNING", "CRITICAL") and data.get("message"):
            return lvl, data["message"], data.get("emergency", "")

    if resolved:
        level = "INFO" if severity in ("LOW", "WARNING") else "WARNING"
        msg = (f"{sensor.name} anomaly (severity={severity}, cause: {cause}) resolved after "
               f"{attempts} attempt(s). Reading normalised to {last_reading} {sensor.unit}.")
        return level, msg, ""

    if severity == "CRITICAL":
        emergency = emergency_protocol_for(sensor)
        return ("CRITICAL",
                f"UNRESOLVED CRITICAL: {sensor.name} at {last_reading} {sensor.unit} after "
                f"{attempts} fix attempt(s). Cause: {cause}. Immediate manual intervention required.",
                emergency)
    if severity == "HIGH":
        return ("CRITICAL",
                f"UNRESOLVED HIGH-SEVERITY: {sensor.name} at {last_reading} {sensor.unit} "
                f"(cause: {cause}) after {attempts} attempt(s). Dispatch maintenance team immediately.",
                "")
    return ("WARNING",
            f"{sensor.name} still outside normal range ({last_reading} {sensor.unit}) after "
            f"{attempts} attempt(s). Cause: {cause}. Schedule manual inspection.",
            "")


def emergency_protocol_for(sensor: Sensor) -> str:
    name = sensor.name.lower()
    for key, protocol in EMERGENCY_PROTOCOLS.items():
        if key in name:
            return protocol
    return "EMERGENCY: Initiating general plant safety protocol. Notify safety officer."


# ──────────────────────────────────────────────
# Full pipeline run
# ──────────────────────────────────────────────

def run_pipeline(sensor_name: str, direction: str, intensity: float, cause: str):
    sensor = SENSORS[sensor_name]

    value = inject_reading(sensor, direction, intensity)
    emit({"event": "reading", "sensor": sensor.name, "value": value,
          "unit": sensor.unit, "range": [sensor.normal_min, sensor.normal_max],
          "cause": cause, "direction": direction})

    # Agent 1
    description = agent1(sensor, cause)
    emit({"event": "agent1_anomaly", "sensor": sensor.name, "description": description,
          "value": value, "unit": sensor.unit})

    # Agent 2
    severity, reasoning = agent2(sensor, description, cause)
    emit({"event": "agent2_severity", "sensor": sensor.name, "severity": severity,
          "reasoning": reasoning})

    # Agent 3 (loop)
    resolved = False
    attempts_used = 0
    last_reading = value
    for attempt in range(1, MAX_RETRIES + 1):
        action = agent3_action(sensor, severity, cause, attempt)
        success, new_val = apply_fix(sensor, severity, attempt)
        attempts_used = attempt
        last_reading = new_val
        emit({"event": "agent3_attempt", "sensor": sensor.name, "attempt": attempt,
              "max": MAX_RETRIES, "action": action, "success": success,
              "new_reading": new_val, "unit": sensor.unit})
        if success:
            resolved = True
            break

    # Agent 4
    level, message, emergency = agent4(sensor, severity, cause, resolved, attempts_used, last_reading)
    emit({"event": "agent4_alert", "sensor": sensor.name, "level": level,
          "message": message, "emergency": emergency, "resolved": resolved,
          "attempts": attempts_used, "severity": severity})

    emit({"event": "done", "sensor": sensor.name, "resolved": resolved,
          "severity": severity, "attempts": attempts_used})


def list_sensors():
    return [
        {"name": s.name, "unit": s.unit,
         "normal_min": s.normal_min, "normal_max": s.normal_max,
         "critical_low": s.critical_low, "critical_high": s.critical_high,
         "value": s.current_value}
        for s in SENSORS.values()
    ]


def main():
    # Announce capabilities + sensor list on startup
    emit({"event": "ready", "sensors": list_sensors(),
          "gemini": gemini_available()})

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            cmd = json.loads(line)
        except json.JSONDecodeError:
            emit({"event": "error", "message": "invalid JSON"})
            continue

        if cmd.get("type") == "list":
            emit({"event": "ready", "sensors": list_sensors(),
                  "gemini": gemini_available()})
        elif cmd.get("type") == "trigger":
            name = cmd.get("sensor")
            if name not in SENSORS:
                emit({"event": "error", "message": f"unknown sensor: {name}"})
                continue
            try:
                run_pipeline(
                    sensor_name=name,
                    direction=cmd.get("direction", "high"),
                    intensity=float(cmd.get("intensity", 0.5)),
                    cause=cmd.get("cause", "unspecified fault"),
                )
            except Exception as e:
                emit({"event": "error", "message": str(e)})
        elif cmd.get("type") == "ping":
            emit({"event": "pong"})
        else:
            emit({"event": "error", "message": f"unknown command: {cmd.get('type')}"})


if __name__ == "__main__":
    main()
