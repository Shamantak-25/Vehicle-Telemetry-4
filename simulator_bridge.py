"""
simulator_bridge.py — Round 2 Detector Bridge
==============================================
Wraps all Round 2 fault detection modules and exposes a single
`SimulatorBridge.process(payload: dict)` method that unified_server.py calls
on every incoming telemetry record.

Returns:
    (composite_score: float, alerts: list[AlertResult])

AlertResult fields used by unified_server.py:
    .module       str   — detector name  e.g. "EngineTempDetector"
    .severity     Enum  — has .value     e.g. "🚨 CRITICAL"
    .layer        Enum  — has .value     e.g. "🚨 CRITICAL" | "⚠️ ANOMALY"
    .score        float — 0–100
    .message      str
    .value        float | None
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ── Severity / Layer enums ────────────────────────────────────────────────────

class Severity(Enum):
    CRITICAL = "CRITICAL"
    WARNING  = "WARNING"
    INFO     = "INFO"

class Layer(Enum):
    CRITICAL = "CRITICAL"
    ANOMALY  = "ANOMALY"
    LOG      = "LOG"


# ── AlertResult ───────────────────────────────────────────────────────────────

@dataclass
class AlertResult:
    module:   str
    severity: Severity
    layer:    Layer
    score:    float
    message:  str
    value:    Optional[float] = None


# ── Vehicle-type thresholds ───────────────────────────────────────────────────

TEMP_LIMITS  = {"SCOOTY": 95, "BIKE": 100, "CAR": 105,
                "PICKUP": 110, "VAN": 110, "TRUCK": 115, "BUS": 118}
SPEED_LIMITS = {"SCOOTY": 60, "BIKE": 120, "CAR": 140,
                "PICKUP": 130, "VAN": 120, "TRUCK": 100, "BUS": 90}
OIL_MIN      = {"SCOOTY": 25, "BIKE": 25, "CAR": 35,
                "PICKUP": 35, "VAN": 35, "TRUCK": 40, "BUS": 40}
AXLE_HEAVY   = {"PICKUP", "VAN", "TRUCK", "BUS"}
TURBO_TYPES  = {"PICKUP", "VAN", "TRUCK", "BUS"}


# ── Individual detector functions ─────────────────────────────────────────────

def _detect_engine_temp(p: dict, vtype: str) -> Optional[AlertResult]:
    temp  = float(p.get("engine_temp", 0))
    limit = TEMP_LIMITS.get(vtype, 110)
    if temp > limit:
        excess = temp - limit
        score  = min(100, 60 + excess * 2)
        return AlertResult(
            module="EngineTempDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=score,
            message=f"🌡️ Engine temp {temp:.1f}°C exceeds limit {limit}°C for {vtype}",
            value=temp,
        )
    return None


def _detect_oil_pressure(p: dict, vtype: str) -> Optional[AlertResult]:
    psi = float(p.get("oil_pressure", 50))
    low = OIL_MIN.get(vtype, 35)
    if psi < low:
        score = min(100, 70 + (low - psi) * 3)
        return AlertResult(
            module="OilPressureDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=score,
            message=f"🛢️ Oil pressure {psi:.1f} PSI dangerously low (min {low} PSI)",
            value=psi,
        )
    return None


def _detect_air_brake(p: dict, vtype: str) -> Optional[AlertResult]:
    if vtype not in ("TRUCK", "BUS"):
        return None
    brake = float(p.get("brake_pressure", 0))
    if brake > 120:
        return AlertResult(
            module="AirBrakeDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=90,
            message=f"💥 Air brake pressure spike {brake:.1f} PSI — possible line failure",
            value=brake,
        )
    return None


def _detect_tyre_pressure(p: dict) -> Optional[AlertResult]:
    tyres = {
        "FL": float(p.get("tyre_pressure_fl", 32)),
        "FR": float(p.get("tyre_pressure_fr", 32)),
        "RL": float(p.get("tyre_pressure_rl", 32)),
        "RR": float(p.get("tyre_pressure_rr", 32)),
    }
    critical_low = {k: v for k, v in tyres.items() if v < 18}
    warning_low  = {k: v for k, v in tyres.items() if 18 <= v < 24}
    if critical_low:
        worst = min(critical_low.values())
        return AlertResult(
            module="TyrePressureDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=85,
            message=f"🔴 Critical tyre pressure — {', '.join(f'{k}:{v:.0f}PSI' for k,v in critical_low.items())}",
            value=worst,
        )
    if warning_low:
        worst = min(warning_low.values())
        return AlertResult(
            module="TyrePressureDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=55,
            message=f"⚠️ Low tyre pressure — {', '.join(f'{k}:{v:.0f}PSI' for k,v in warning_low.items())}",
            value=worst,
        )
    return None


def _detect_battery(p: dict) -> Optional[AlertResult]:
    batt = float(p.get("battery_level", 100))
    volt = float(p.get("alternator_voltage", 14))
    if batt < 10 or volt < 11.5:
        return AlertResult(
            module="BatteryDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=80,
            message=f"🔋 Battery critical — {batt:.1f}% / {volt:.1f}V",
            value=batt,
        )
    if batt < 20 or volt < 13.0:
        return AlertResult(
            module="BatteryDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=50,
            message=f"🔋 Battery low — {batt:.1f}% / {volt:.1f}V",
            value=batt,
        )
    return None


def _detect_axle_overload(p: dict, vtype: str) -> Optional[AlertResult]:
    if vtype not in AXLE_HEAVY:
        return None
    load = float(p.get("load_weight_pct", 0))
    if load > 95:
        return AlertResult(
            module="AxleOverloadDetector",
            severity=Severity.CRITICAL,
            layer=Layer.CRITICAL,
            score=88,
            message=f"⚖️ Axle overload {load:.1f}% — exceeds safe capacity",
            value=load,
        )
    return None


def _detect_vibration(p: dict) -> Optional[AlertResult]:
    vib = float(p.get("engine_vibration", 0))
    if vib > 8:
        return AlertResult(
            module="VibrationDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=60,
            message=f"📳 High engine vibration {vib:.2f} — possible misfire or bearing wear",
            value=vib,
        )
    return None


def _detect_turbo(p: dict, vtype: str) -> Optional[AlertResult]:
    if vtype not in TURBO_TYPES:
        return None
    boost = float(p.get("turbo_boost", 0))
    if boost > 25:
        return AlertResult(
            module="TurboDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=62,
            message=f"💨 Turbo over-boost {boost:.1f} PSI",
            value=boost,
        )
    return None


def _detect_fuel_leak(p: dict) -> Optional[AlertResult]:
    fuel = float(p.get("fuel_level", 100))
    fault = str(p.get("active_fault", ""))
    if "FUEL_LEAK" in fault or (0 < fuel < 5):
        return AlertResult(
            module="FuelLeakDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=65,
            message=f"⛽ Possible fuel leak — level at {fuel:.1f}%",
            value=fuel,
        )
    return None


def _detect_overspeed(p: dict, vtype: str) -> Optional[AlertResult]:
    speed = float(p.get("speed", 0))
    limit = SPEED_LIMITS.get(vtype, 120)
    if speed > limit:
        return AlertResult(
            module="OverspeedDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=55,
            message=f"⚡ Overspeed {speed:.1f} km/h — limit {limit} km/h for {vtype}",
            value=speed,
        )
    return None


def _detect_driver_behavior(p: dict) -> Optional[AlertResult]:
    harsh_b = bool(p.get("harsh_braking", False))
    harsh_a = bool(p.get("harsh_acceleration", False))
    if harsh_b or harsh_a:
        events = []
        if harsh_b: events.append("harsh braking")
        if harsh_a: events.append("harsh acceleration")
        return AlertResult(
            module="DriverBehaviorDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=45,
            message=f"🚗 Driver behaviour event: {', '.join(events)}",
            value=None,
        )
    return None


def _detect_belt_chain_slip(p: dict) -> Optional[AlertResult]:
    fault = str(p.get("active_fault", ""))
    vib   = float(p.get("engine_vibration", 0))
    if "BELT" in fault or "CHAIN" in fault or (vib > 6 and float(p.get("rpm", 0)) > 4000):
        return AlertResult(
            module="BeltChainSlipDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=58,
            message="⛓️ Possible belt/chain slip — high vibration at elevated RPM",
            value=vib,
        )
    return None


def _detect_brake_wear(p: dict) -> Optional[AlertResult]:
    fault = str(p.get("active_fault", ""))
    if "BRAKE_WEAR" in fault:
        return AlertResult(
            module="BrakeWearDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=52,
            message="🛑 Brake wear detected — pad thickness likely below threshold",
            value=None,
        )
    return None


def _detect_alignment(p: dict) -> Optional[AlertResult]:
    steer = abs(float(p.get("steering_angle", 0)))
    speed = float(p.get("speed", 0))
    if speed > 40 and steer > 30:
        return AlertResult(
            module="AlignmentDetector",
            severity=Severity.WARNING,
            layer=Layer.ANOMALY,
            score=40,
            message=f"🔄 Persistent steering drift {steer:.1f}° at {speed:.0f} km/h — check alignment",
            value=steer,
        )
    return None


# ── All detectors in order ────────────────────────────────────────────────────

_DETECTORS = [
    lambda p, vt: _detect_engine_temp(p, vt),
    lambda p, vt: _detect_oil_pressure(p, vt),
    lambda p, vt: _detect_air_brake(p, vt),
    lambda p, vt: _detect_tyre_pressure(p),
    lambda p, vt: _detect_battery(p),
    lambda p, vt: _detect_axle_overload(p, vt),
    lambda p, vt: _detect_vibration(p),
    lambda p, vt: _detect_turbo(p, vt),
    lambda p, vt: _detect_fuel_leak(p),
    lambda p, vt: _detect_overspeed(p, vt),
    lambda p, vt: _detect_driver_behavior(p),
    lambda p, vt: _detect_belt_chain_slip(p),
    lambda p, vt: _detect_brake_wear(p),
    lambda p, vt: _detect_alignment(p),
]


# ── SimulatorBridge ───────────────────────────────────────────────────────────

class SimulatorBridge:
    """
    Drop-in bridge consumed by unified_server.py.

    Usage:
        bridge = SimulatorBridge()
        score, alerts = bridge.process(payload_dict)
    """

    def __init__(self):
        self._seen_vehicles: set[str] = set()

    def process(self, payload: dict) -> tuple[float, list[AlertResult]]:
        """
        Run all detectors against one telemetry payload.

        Returns:
            composite_score (float): 0–100, lower = more faults
            alerts          (list[AlertResult]): zero or more fired alerts
        """
        vtype = str(payload.get("vehicle_type", "CAR")).upper()
        vid   = str(payload.get("vehicle_id", ""))
        if vid:
            self._seen_vehicles.add(vid)

        alerts: list[AlertResult] = []
        for detector in _DETECTORS:
            try:
                result = detector(payload, vtype)
                if result is not None:
                    alerts.append(result)
            except Exception:
                pass  # never crash the telemetry pipeline

        # Composite health score: start at 100, deduct per alert severity
        deduction = sum(
            (30 if a.severity == Severity.CRITICAL else
             15 if a.severity == Severity.WARNING  else 5)
            for a in alerts
        )
        composite_score = max(0.0, 100.0 - deduction)

        return composite_score, alerts

    def vehicle_count(self) -> int:
        """Returns count of unique vehicle IDs seen so far."""
        return len(self._seen_vehicles)