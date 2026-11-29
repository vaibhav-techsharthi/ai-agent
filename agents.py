"""
agents.py — Four-agent pipeline for XYZ Industrial Plant monitoring.

Agent 1 – AnomalyDetectorAgent   : scans all sensors, flags anomalies
Agent 2 – SeverityAssessorAgent  : classifies each anomaly's severity
Agent 3 – FixerAgent             : attempts automated remediation (loops until fixed or max retries)
Agent 4 – AlertAgent             : notifies operators; takes emergency action on CRITICAL faults
"""

import time
import random
from dataclasses import dataclass, field
from typing import Optional
from colorama import Fore, Style, init as colorama_init

from sensors import Sensor
from gemini_client import ask_gemini, ask_gemini_json, gemini_available

colorama_init(autoreset=True)


# ──────────────────────────────────────────────
# Shared data structures
# ──────────────────────────────────────────────

@dataclass
class AnomalyReport:
    sensor: Sensor
    reading: float
    anomaly_description: str = ""


@dataclass
class SeverityReport:
    anomaly: AnomalyReport
    severity: str          # "LOW" | "WARNING" | "HIGH" | "CRITICAL"
    reasoning: str = ""


@dataclass
class FixAttempt:
    severity_report: SeverityReport
    attempt_number: int
    action_taken: str = ""
    success: bool = False
    new_reading: Optional[float] = None


@dataclass
class AlertRecord:
    fix_attempt: FixAttempt
    alert_level: str        # "INFO" | "WARNING" | "CRITICAL"
    alert_message: str = ""
    emergency_action: str = ""


# ──────────────────────────────────────────────
# Agent 1 – Anomaly Detector
# ──────────────────────────────────────────────

class AnomalyDetectorAgent:
    """
    Responsibility: Examine all sensor readings each cycle.
    Identify and describe any reading that falls outside the normal range.
    Uses Gemini to generate a human-readable anomaly description when available.
    """

    SYSTEM = (
        "You are Agent 1 — AnomalyDetector for Aurex Process Industries Unit 7. "
        "Given a sensor name, its reading, unit, and normal range, write ONE concise sentence "
        "describing why this reading is anomalous and what physical issue it might indicate. "
        "Be technical but clear. Max 30 words."
    )

    def run(self, sensors: list[Sensor]) -> list[AnomalyReport]:
        reports: list[AnomalyReport] = []
        print(f"\n{Fore.CYAN}{'─'*60}")
        print(f"{Fore.CYAN}  AGENT 1 · ANOMALY DETECTOR")
        print(f"{Fore.CYAN}{'─'*60}{Style.RESET_ALL}")

        anomalous = [s for s in sensors if s.is_anomalous()]
        normal_count = len(sensors) - len(anomalous)
        print(f"  Scanned {len(sensors)} sensors → "
              f"{Fore.GREEN}{normal_count} normal{Style.RESET_ALL}, "
              f"{Fore.YELLOW}{len(anomalous)} anomalous{Style.RESET_ALL}")

        for sensor in anomalous:
            desc = self._describe(sensor)
            report = AnomalyReport(
                sensor=sensor,
                reading=sensor.current_value,
                anomaly_description=desc,
            )
            reports.append(report)
            print(f"  {Fore.YELLOW}↳ ANOMALY: {sensor.name} = "
                  f"{sensor.current_value} {sensor.unit}{Style.RESET_ALL}")
            print(f"    {desc}")

        if not anomalous:
            print(f"  {Fore.GREEN}✓ All sensors within normal range.{Style.RESET_ALL}")

        return reports

    def _describe(self, sensor: Sensor) -> str:
        if gemini_available():
            prompt = (
                f"Sensor: {sensor.name}\n"
                f"Reading: {sensor.current_value} {sensor.unit}\n"
                f"Normal range: [{sensor.normal_min} – {sensor.normal_max}] {sensor.unit}\n"
                f"Critical thresholds: low={sensor.critical_low}, high={sensor.critical_high}\n"
                "Describe the anomaly in one sentence."
            )
            reply = ask_gemini(prompt, self.SYSTEM)
            if reply:
                return reply

        # ── Rule-based fallback ──
        v = sensor.current_value
        direction = "above normal" if v > sensor.normal_max else "below normal"
        pct = abs(v - (sensor.normal_max if v > sensor.normal_max else sensor.normal_min))
        pct_rel = round(pct / (sensor.normal_max - sensor.normal_min) * 100, 1)
        return (
            f"{sensor.name} is {direction} by {pct_rel}% "
            f"({v} {sensor.unit}; expected {sensor.normal_min}–{sensor.normal_max})."
        )


# ──────────────────────────────────────────────
# Agent 2 – Severity Assessor
# ──────────────────────────────────────────────

class SeverityAssessorAgent:
    """
    Responsibility: For each anomaly, classify severity.
    Levels: LOW → WARNING → HIGH → CRITICAL
    Uses Gemini for contextual reasoning when available.
    """

    SYSTEM = (
        "You are Agent 2 — SeverityAssessor for Aurex Process Industries Unit 7. "
        "Given a sensor anomaly, classify its severity as one of: LOW, WARNING, HIGH, CRITICAL. "
        "Reply with valid JSON only: {\"severity\": \"<LEVEL>\", \"reasoning\": \"<one sentence>\"}. "
        "CRITICAL = immediate danger to equipment or personnel. "
        "HIGH = significant risk of damage. "
        "WARNING = degraded performance. "
        "LOW = minor deviation, monitor only."
    )

    def run(self, anomalies: list[AnomalyReport]) -> list[SeverityReport]:
        reports: list[SeverityReport] = []
        print(f"\n{Fore.MAGENTA}{'─'*60}")
        print(f"{Fore.MAGENTA}  AGENT 2 · SEVERITY ASSESSOR")
        print(f"{Fore.MAGENTA}{'─'*60}{Style.RESET_ALL}")

        if not anomalies:
            print(f"  {Fore.GREEN}No anomalies to assess.{Style.RESET_ALL}")
            return reports

        for anomaly in anomalies:
            severity, reasoning = self._assess(anomaly)
            report = SeverityReport(
                anomaly=anomaly,
                severity=severity,
                reasoning=reasoning,
            )
            reports.append(report)
            color = self._severity_color(severity)
            print(f"  {color}[{severity}]{Style.RESET_ALL} "
                  f"{anomaly.sensor.name}: {reasoning}")

        return reports

    def _assess(self, anomaly: AnomalyReport) -> tuple[str, str]:
        if gemini_available():
            prompt = (
                f"Sensor: {anomaly.sensor.name}\n"
                f"Reading: {anomaly.reading} {anomaly.sensor.unit}\n"
                f"Normal range: [{anomaly.sensor.normal_min} – {anomaly.sensor.normal_max}]\n"
                f"Critical thresholds: low={anomaly.sensor.critical_low}, "
                f"high={anomaly.sensor.critical_high}\n"
                f"Anomaly description: {anomaly.anomaly_description}\n"
                "Classify the severity."
            )
            data = ask_gemini_json(prompt, self.SYSTEM)
            if data.get("severity") and data.get("reasoning"):
                sev = data["severity"].upper().strip()
                if sev in ("LOW", "WARNING", "HIGH", "CRITICAL"):
                    return sev, data["reasoning"]

        # ── Rule-based fallback ──
        return anomaly.sensor.severity_category(), self._rule_reasoning(anomaly)

    @staticmethod
    def _rule_reasoning(anomaly: AnomalyReport) -> str:
        s = anomaly.sensor
        v = anomaly.reading
        if v <= s.critical_low or v >= s.critical_high:
            return f"Reading has crossed critical threshold ({s.critical_low}/{s.critical_high})."
        range_span = s.normal_max - s.normal_min
        deviation = (
            abs(v - s.normal_max) if v > s.normal_max else abs(v - s.normal_min)
        )
        pct = deviation / range_span * 100
        if pct > 20:
            return f"Severe deviation of {pct:.1f}% beyond normal range."
        return f"Moderate deviation of {pct:.1f}% beyond normal range."

    @staticmethod
    def _severity_color(severity: str) -> str:
        return {
            "LOW":      Fore.GREEN,
            "WARNING":  Fore.YELLOW,
            "HIGH":     Fore.LIGHTYELLOW_EX,
            "CRITICAL": Fore.RED,
        }.get(severity, Fore.WHITE)


# ──────────────────────────────────────────────
# Agent 3 – Fixer (runs in a retry loop)
# ──────────────────────────────────────────────

class FixerAgent:
    """
    Responsibility: Attempt automated remediation for each severity report.
    Loops up to MAX_RETRIES times per sensor until the reading normalises
    or retries are exhausted.
    Uses Gemini to propose a corrective action when available.
    """

    MAX_RETRIES = 3
    RETRY_DELAY = 0.6   # seconds between retries (shortened for simulation speed)

    SYSTEM = (
        "You are Agent 3 — FixerAgent for Aurex Process Industries Unit 7. "
        "Given a sensor severity report, suggest ONE concrete automated remediation action "
        "(e.g. 'reduce coolant valve by 15%', 'engage backup pressure relief valve', "
        "'throttle motor RPM to 60%'). Reply with JSON only: "
        "{\"action\": \"<action string>\", \"expected_effect\": \"<one sentence>\"}. "
        "Be specific and actionable."
    )

    def run(self, severity_reports: list[SeverityReport]) -> list[FixAttempt]:
        all_attempts: list[FixAttempt] = []
        print(f"\n{Fore.BLUE}{'─'*60}")
        print(f"{Fore.BLUE}  AGENT 3 · FIXER  (max {self.MAX_RETRIES} retries per sensor)")
        print(f"{Fore.BLUE}{'─'*60}{Style.RESET_ALL}")

        if not severity_reports:
            print(f"  {Fore.GREEN}Nothing to fix.{Style.RESET_ALL}")
            return all_attempts

        for report in severity_reports:
            sensor = report.anomaly.sensor
            print(f"\n  {Fore.BLUE}Fixing: {sensor.name} "
                  f"[{report.severity}]{Style.RESET_ALL}")

            final_attempt = None
            for attempt_num in range(1, self.MAX_RETRIES + 1):
                action = self._propose_action(report, attempt_num)
                success, new_val = self._apply_fix(sensor, report.severity, attempt_num)

                attempt = FixAttempt(
                    severity_report=report,
                    attempt_number=attempt_num,
                    action_taken=action,
                    success=success,
                    new_reading=new_val,
                )
                all_attempts.append(attempt)
                final_attempt = attempt

                status_icon = f"{Fore.GREEN}✓{Style.RESET_ALL}" if success else f"{Fore.RED}✗{Style.RESET_ALL}"
                print(f"    Attempt {attempt_num}/{self.MAX_RETRIES} {status_icon}  "
                      f"Action: {action}")
                print(f"    New reading: {new_val} {sensor.unit}  "
                      f"({'within range' if success else 'still anomalous'})")

                if success:
                    break
                if attempt_num < self.MAX_RETRIES:
                    time.sleep(self.RETRY_DELAY)

            if final_attempt and not final_attempt.success:
                print(f"    {Fore.RED}⚠ Could not normalise {sensor.name} "
                      f"after {self.MAX_RETRIES} attempts.{Style.RESET_ALL}")

        return all_attempts

    def _propose_action(self, report: SeverityReport, attempt: int) -> str:
        if gemini_available():
            sensor = report.anomaly.sensor
            prompt = (
                f"Sensor: {sensor.name}\n"
                f"Reading: {sensor.current_value} {sensor.unit}\n"
                f"Normal range: [{sensor.normal_min} – {sensor.normal_max}]\n"
                f"Severity: {report.severity}\n"
                f"Attempt: {attempt} of {self.MAX_RETRIES}\n"
                "Propose a corrective action."
            )
            data = ask_gemini_json(prompt, self.SYSTEM)
            if data.get("action"):
                return data["action"]

        # ── Rule-based fallback ──
        return self._rule_action(report, attempt)

    @staticmethod
    def _rule_action(report: SeverityReport, attempt: int) -> str:
        sensor = report.anomaly.sensor
        v = sensor.current_value
        name_lower = sensor.name.lower()
        too_high = v > sensor.normal_max

        actions_high = {
            "temperature": ["Reduce heater power by 20%",
                            "Open cooling valve fully",
                            "Trigger emergency coolant flush"],
            "pressure":    ["Open pressure relief valve 25%",
                            "Engage secondary relief valve",
                            "Emergency depressurisation initiated"],
            "flow":        ["Throttle pump to 70% capacity",
                            "Reduce inlet valve aperture by 30%",
                            "Engage flow bypass circuit"],
            "vibration":   ["Reduce motor RPM by 15%",
                            "Engage vibration dampeners",
                            "Shut down motor for inspection"],
            "ph":          ["Add neutralising agent (base) 0.5L",
                            "Increase neutralisation agent flow",
                            "Flush tank with buffer solution"],
            "humidity":    ["Activate dehumidifier",
                            "Increase ventilation fan speed",
                            "Open exhaust dampers"],
            "voltage":     ["Switch to voltage regulator mode",
                            "Engage UPS load shedding",
                            "Isolate non-critical loads"],
        }
        actions_low = {
            "temperature": ["Increase heater power by 15%",
                            "Close cooling valve partially",
                            "Switch to backup heater"],
            "pressure":    ["Increase pump pressure by 10%",
                            "Close pressure bypass valve",
                            "Start secondary pressure pump"],
            "flow":        ["Open inlet valve 20% more",
                            "Increase pump speed to 110%",
                            "Open secondary inlet line"],
            "vibration":   ["Check bearing lubrication",
                            "Re-balance rotor assembly",
                            "Inspect and tighten mounting bolts"],
            "ph":          ["Add acidic buffer 0.3L",
                            "Increase acid dosing pump rate",
                            "Drain and refill with calibrated solution"],
            "humidity":    ["Activate humidifier",
                            "Reduce exhaust fan speed",
                            "Close fresh-air dampers"],
            "voltage":     ["Check and re-engage power supply",
                            "Switch to alternative power feed",
                            "Reset main circuit breaker"],
        }

        bank = actions_high if too_high else actions_low
        for key, actions in bank.items():
            if key in name_lower:
                idx = min(attempt - 1, len(actions) - 1)
                return actions[idx]
        return f"{'Reduce' if too_high else 'Increase'} {sensor.name} by step {attempt}"

    @staticmethod
    def _apply_fix(sensor: Sensor, severity: str, attempt: int) -> tuple[bool, float]:
        """
        Simulates the physical effect of a fix.
        Higher severity → lower chance of success on first attempt.
        Each retry improves odds.
        """
        base_success = {
            "LOW":      0.90,
            "WARNING":  0.70,
            "HIGH":     0.50,
            "CRITICAL": 0.30,
        }.get(severity, 0.50)

        # Each retry adds 15% success probability
        prob = min(0.95, base_success + (attempt - 1) * 0.15)

        if random.random() < prob:
            # Simulate reading returning to normal range
            new_val = round(
                random.uniform(
                    sensor.normal_min + 0.05 * (sensor.normal_max - sensor.normal_min),
                    sensor.normal_max - 0.05 * (sensor.normal_max - sensor.normal_min),
                ),
                2,
            )
            sensor.current_value = new_val
            return True, new_val
        else:
            # Partial improvement but still out of range
            v = sensor.current_value
            if v > sensor.normal_max:
                new_val = round(v * random.uniform(0.80, 0.95), 2)
            else:
                new_val = round(v * random.uniform(1.05, 1.20), 2)
            sensor.current_value = new_val
            return False, new_val


# ──────────────────────────────────────────────
# Agent 4 – Alert Agent
# ──────────────────────────────────────────────

class AlertAgent:
    """
    Responsibility:
      - Compile an operator alert for every fix attempt.
      - For CRITICAL unfixed issues, take emergency actions (plant-level responses).
    Uses Gemini to draft alert messages when available.
    """

    SYSTEM = (
        "You are Agent 4 — AlertAgent for Aurex Process Industries Unit 7. "
        "Write a concise operator alert for the given sensor incident. "
        "Reply with JSON only: "
        "{\"alert_level\": \"INFO|WARNING|CRITICAL\", "
        "\"alert_message\": \"<2-3 sentences for operator>\", "
        "\"emergency_action\": \"<if CRITICAL: specific emergency step, else empty string>\"}."
    )

    EMERGENCY_PROTOCOLS = {
        "temperature": "EMERGENCY: Initiating reactor SCRAM and activating fire suppression.",
        "pressure":    "EMERGENCY: Triggering pressure vessel blowdown and evacuating zone.",
        "flow":        "EMERGENCY: Closing all isolation valves and stopping primary pump.",
        "vibration":   "EMERGENCY: Emergency stop of machinery; locking out energy sources.",
        "ph":          "EMERGENCY: Stopping chemical feed; activating spill containment.",
        "humidity":    "EMERGENCY: Activating fire suppression system; evacuating area.",
        "voltage":     "EMERGENCY: Grid isolation initiated; switching to backup power grid.",
    }

    def run(self, fix_attempts: list[FixAttempt]) -> list[AlertRecord]:
        records: list[AlertRecord] = []
        print(f"\n{Fore.RED}{'─'*60}")
        print(f"{Fore.RED}  AGENT 4 · ALERT AGENT")
        print(f"{Fore.RED}{'─'*60}{Style.RESET_ALL}")

        if not fix_attempts:
            print(f"  {Fore.GREEN}No incidents to report.{Style.RESET_ALL}")
            return records

        # Deduplicate: keep only the LAST attempt per sensor
        last_per_sensor: dict[str, FixAttempt] = {}
        for fa in fix_attempts:
            last_per_sensor[fa.severity_report.anomaly.sensor.name] = fa

        for sensor_name, fa in last_per_sensor.items():
            alert_level, message, emergency = self._compose_alert(fa)
            record = AlertRecord(
                fix_attempt=fa,
                alert_level=alert_level,
                alert_message=message,
                emergency_action=emergency,
            )
            records.append(record)

            color = {
                "INFO":     Fore.GREEN,
                "WARNING":  Fore.YELLOW,
                "CRITICAL": Fore.RED,
            }.get(alert_level, Fore.WHITE)

            print(f"\n  {color}[{alert_level}] {sensor_name}{Style.RESET_ALL}")
            print(f"  {message}")
            if emergency:
                print(f"  {Fore.RED}{Style.BRIGHT}{emergency}{Style.RESET_ALL}")
                self._execute_emergency(fa.severity_report.anomaly.sensor, emergency)

        return records

    def _compose_alert(self, fa: FixAttempt) -> tuple[str, str, str]:
        severity  = fa.severity_report.severity
        sensor    = fa.severity_report.anomaly.sensor
        fixed     = fa.success

        if gemini_available():
            prompt = (
                f"Sensor: {sensor.name}\n"
                f"Original reading: {fa.severity_report.anomaly.reading} {sensor.unit}\n"
                f"Severity: {severity}\n"
                f"Fix attempts: {fa.attempt_number}\n"
                f"Resolved: {fixed}\n"
                f"Last reading: {fa.new_reading} {sensor.unit}\n"
                "Compose the operator alert."
            )
            data = ask_gemini_json(prompt, self.SYSTEM)
            if data.get("alert_level") and data.get("alert_message"):
                lvl = data["alert_level"].upper()
                if lvl in ("INFO", "WARNING", "CRITICAL"):
                    return lvl, data["alert_message"], data.get("emergency_action", "")

        # ── Rule-based fallback ──
        return self._rule_alert(fa)

    def _rule_alert(self, fa: FixAttempt) -> tuple[str, str, str]:
        severity = fa.severity_report.severity
        sensor   = fa.severity_report.anomaly.sensor
        fixed    = fa.success

        if fixed:
            level   = "INFO" if severity in ("LOW", "WARNING") else "WARNING"
            message = (
                f"{sensor.name} anomaly (severity={severity}) resolved after "
                f"{fa.attempt_number} attempt(s). "
                f"Reading normalised to {fa.new_reading} {sensor.unit}. No further action needed."
            )
            emergency = ""
        else:
            if severity == "CRITICAL":
                level     = "CRITICAL"
                emergency = self._get_emergency_protocol(sensor)
                message   = (
                    f"UNRESOLVED CRITICAL: {sensor.name} still at {fa.new_reading} {sensor.unit} "
                    f"after {fa.attempt_number} automated fix attempt(s). "
                    "Immediate manual intervention required."
                )
            elif severity == "HIGH":
                level     = "CRITICAL"
                emergency = ""
                message   = (
                    f"UNRESOLVED HIGH-SEVERITY: {sensor.name} at {fa.new_reading} {sensor.unit}. "
                    f"Automated remediation failed after {fa.attempt_number} attempt(s). "
                    "Dispatch maintenance team immediately."
                )
            else:
                level     = "WARNING"
                emergency = ""
                message   = (
                    f"{sensor.name} still outside normal range ({fa.new_reading} {sensor.unit}) "
                    f"after {fa.attempt_number} attempt(s). Schedule manual inspection."
                )

        return level, message, emergency

    def _get_emergency_protocol(self, sensor: Sensor) -> str:
        name_lower = sensor.name.lower()
        for key, protocol in self.EMERGENCY_PROTOCOLS.items():
            if key in name_lower:
                return protocol
        return "EMERGENCY: Initiating general plant safety protocol. Notify safety officer."

    @staticmethod
    def _execute_emergency(sensor: Sensor, action: str):
        """Simulate the physical execution of an emergency action."""
        print(f"\n  {Fore.RED}{Style.BRIGHT}  ╔══════════════════════════════════════╗")
        print(f"  ║  🚨  EMERGENCY ACTION EXECUTING    ║")
        print(f"  ║  Sensor : {sensor.name[:36]:<36}  ║")
        print(f"  ╚══════════════════════════════════════╝{Style.RESET_ALL}")
        time.sleep(0.3)
        print(f"  {Fore.RED}  → Action confirmed and logged to safety system.{Style.RESET_ALL}")
        print(f"  {Fore.RED}  → Plant safety officer notified via SMS + PA system.{Style.RESET_ALL}")
        print(f"  {Fore.RED}  → Incident ID generated for post-event review.{Style.RESET_ALL}")
