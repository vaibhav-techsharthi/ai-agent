"""
sensors.py — Simulates industrial sensors for XYZ Manufacturing Plant.

Each sensor has:
  - a normal operating range
  - a current reading that drifts each tick
  - a chance of injecting a fault (anomalous reading)
"""

import random
import time
from dataclasses import dataclass, field
from typing import Optional


# ──────────────────────────────────────────────
# Sensor definition
# ──────────────────────────────────────────────

@dataclass
class Sensor:
    name: str                    # e.g. "Temperature_Reactor_1"
    unit: str                    # e.g. "°C"
    normal_min: float            # lower bound of safe range
    normal_max: float            # upper bound of safe range
    critical_low: float          # danger threshold (too low)
    critical_high: float         # danger threshold (too high)
    current_value: float = field(init=False)
    fault_probability: float = 0.15   # chance per tick of injecting a fault

    def __post_init__(self):
        # Start at a random nominal value
        self.current_value = round(
            random.uniform(self.normal_min, self.normal_max), 2
        )

    def tick(self) -> float:
        """Advance the sensor one time step and return the new reading."""
        if random.random() < self.fault_probability:
            # Inject a fault: overshoot or undershoot
            if random.random() < 0.5:
                # spike high
                self.current_value = round(
                    random.uniform(self.normal_max * 1.1, self.critical_high * 1.2), 2
                )
            else:
                # drop low
                self.current_value = round(
                    random.uniform(self.critical_low * 0.5, self.normal_min * 0.9), 2
                )
        else:
            # Small random drift within normal range
            drift = random.uniform(-0.5, 0.5) * (self.normal_max - self.normal_min) * 0.05
            self.current_value = round(
                max(self.critical_low * 0.6,
                    min(self.critical_high * 1.1,
                        self.current_value + drift)),
                2
            )
        return self.current_value

    def is_anomalous(self) -> bool:
        return (
            self.current_value < self.normal_min
            or self.current_value > self.normal_max
        )

    def severity_category(self) -> str:
        """Return a rough severity based purely on threshold distances."""
        v = self.current_value
        if v <= self.critical_low or v >= self.critical_high:
            return "CRITICAL"
        # within 10% of normal boundary → WARNING
        low_warn  = self.normal_min + 0.10 * (self.normal_max - self.normal_min)
        high_warn = self.normal_max - 0.10 * (self.normal_max - self.normal_min)
        if v < low_warn or v > high_warn:
            return "WARNING"
        return "NORMAL"

    def __str__(self):
        flag = "⚠ " if self.is_anomalous() else "  "
        return (
            f"{flag}{self.name:30s} "
            f"{self.current_value:>8.2f} {self.unit:<6s} "
            f"[{self.normal_min} – {self.normal_max}]  "
            f"severity={self.severity_category()}"
        )


# ──────────────────────────────────────────────
# Factory: create the XYZ plant sensor suite
# ──────────────────────────────────────────────

def create_xyz_plant_sensors() -> list[Sensor]:
    return [
        Sensor("Temperature_Reactor_1",   "°C",   180, 240,  50,  310, fault_probability=0.18),
        Sensor("Temperature_Reactor_2",   "°C",   170, 230,  50,  300, fault_probability=0.15),
        Sensor("Pressure_Boiler_Main",    "bar",    4,  10,   1,   15, fault_probability=0.20),
        Sensor("Pressure_Pipeline_A",     "bar",    2,   7,   0.5,  12, fault_probability=0.15),
        Sensor("Flow_Rate_Coolant",       "L/min", 50, 150,  10,  200, fault_probability=0.12),
        Sensor("Vibration_Motor_1",       "mm/s",  0,   8,   0,   20, fault_probability=0.10),
        Sensor("Vibration_Motor_2",       "mm/s",  0,   8,   0,   20, fault_probability=0.10),
        Sensor("pH_Chemical_Tank",        "pH",    6,   8,   3,   11, fault_probability=0.08),
        Sensor("Humidity_Storage_Room",   "%RH",  30,  60,  10,   90, fault_probability=0.07),
        Sensor("Voltage_Main_Bus",        "V",   210, 240, 180,  260, fault_probability=0.12),
    ]
