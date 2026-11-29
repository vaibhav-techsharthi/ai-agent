"""
orchestrator.py — Coordinates the four-agent pipeline.

Pipeline per cycle:
  ┌───────────────────────────────────────────────┐
  │  LOOP (Agents 1 → 2 → 3, up to MAX_LOOPS)     │
  │  Agent 1: detect anomalous sensor readings    │
  │  Agent 2: assess severity of each anomaly     │
  │  Agent 3: attempt automated fixes             │
  │  → repeat loop while anomalies remain        │
  └───────────────────────────────────────────────┘
  Agent 4: alert operators / take emergency action

Agent 4 always runs at the end of every cycle, and takes
immediate emergency action when severity is CRITICAL
and the fixer could not resolve the issue.
"""

import time
from colorama import Fore, Style

from sensors import Sensor, create_xyz_plant_sensors
from agents import (
    AnomalyDetectorAgent,
    SeverityAssessorAgent,
    FixerAgent,
    AlertAgent,
    AnomalyReport,
    SeverityReport,
    FixAttempt,
)


class Orchestrator:
    MAX_AGENT_LOOPS = 2          # 1→2→3 iterations per cycle
    CYCLE_DELAY = 2.0            # seconds between monitoring cycles

    def __init__(self, sensors: list[Sensor] | None = None):
        self.sensors = sensors or create_xyz_plant_sensors()
        self.detector = AnomalyDetectorAgent()
        self.assessor = SeverityAssessorAgent()
        self.fixer = FixerAgent()
        self.alerter = AlertAgent()

        self.cycle_count = 0
        self.total_anomalies = 0
        self.total_fixed = 0
        self.emergency_actions = 0

    def run_cycle(self) -> dict:
        """Run one complete monitoring cycle. Returns a cycle summary dict."""
        self.cycle_count += 1

        print(f"\n{Style.BRIGHT}{Fore.WHITE}")
        print("═" * 62)
        print(f"  MONITORING CYCLE {self.cycle_count} — AUREX PROCESS PLANT")
        print("═" * 62 + Style.RESET_ALL)

        # ── Advance all sensors ──
        print("\n  Sensor readings:")
        for s in self.sensors:
            s.tick()
            print(f"    {s}")

        all_fix_attempts: list[FixAttempt] = []

        # ── LOOP: Agents 1 → 2 → 3 ──
        for loop_num in range(1, self.MAX_AGENT_LOOPS + 1):
            print(f"\n{Fore.CYAN}{Style.DIM}  ── Agent loop {loop_num}/{self.MAX_AGENT_LOOPS} ──{Style.RESET_ALL}")

            anomalies = self.detector.run(self.sensors)
            self.total_anomalies += len(anomalies)

            if not anomalies:
                break   # nothing to assess or fix

            severity_reports = self.assessor.run(anomalies)

            # Extract CRITICAL unresolved for emergency signalling
            fix_attempts = self.fixer.run(severity_reports)
            all_fix_attempts.extend(fix_attempts)
            self.total_fixed += sum(1 for fa in fix_attempts if fa.success)

            # If everything was fixed, no need for another loop
            remaining = [s for s in self.sensors if s.is_anomalous()]
            if not remaining:
                break

        # ── Agent 4: Alerts (and emergency actions) ──
        alerts = self.alerter.run(all_fix_attempts)
        self.emergency_actions += sum(
            1 for a in alerts if a.emergency_action
        )

        return {
            "cycle": self.cycle_count,
            "anomalies": self.total_anomalies,
            "fixed": self.total_fixed,
            "alerts": len(alerts),
        }

    def run_forever(self, max_cycles: int | None = None, delay: float | None = None):
        """Run monitoring cycles until interrupted or max_cycles reached."""
        delay = delay if delay is not None else self.CYCLE_DELAY
        print(f"{Fore.GREEN}{Style.BRIGHT}")
        print("╔══════════════════════════════════════════════════════════╗")
        print("║   AUREX PROCESS INDUSTRIES · UNIT 7   ║")
        print("╚════════════════════════════════════════════════════════╝")
        print(Style.RESET_ALL)
        print("  Agents online: [1] AnomalyDetector  [2] SeverityAssessor")
        print("                 [3] Fixer (looped)    [4] AlertAgent")
        print(f"  Monitoring {len(self.sensors)} sensors. Press Ctrl+C to stop.\n")

        try:
            cycles = 0
            while True:
                self.run_cycle()
                cycles += 1
                if max_cycles is not None and cycles >= max_cycles:
                    break
                time.sleep(delay)
        except KeyboardInterrupt:
            print(f"\n\n{Fore.YELLOW}Monitoring stopped by user.{Style.RESET_ALL}")
        self.print_summary()

    def print_summary(self):
        print(f"\n{Fore.CYAN}{Style.BRIGHT}")
        print("═" * 62)
        print("  SESSION SUMMARY")
        print("═" * 62)
        print(f"{Style.RESET_ALL}"
              f"  Cycles executed    : {self.cycle_count}\n"
              f"  Anomalies detected : {self.total_anomalies}\n"
              f"  Fixes applied      : {self.total_fixed}\n"
              f"  Emergency actions  : {self.emergency_actions}\n")
