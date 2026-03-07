"""
db/alert_ticket_bridge.py
==========================
Converts a fault alert into a maintenance ticket automatically.
Called whenever a CRITICAL or WARNING alert fires.
"""

import uuid
from datetime import datetime, timedelta
from db.database import tickets_col, get_org_for_vehicle

ALERT_TO_TICKET = {
    "EngineTempDetector":    ("P0", "ENGINE_INSPECTION",     ["Check coolant level","Inspect radiator","Check thermostat","Pressure test cooling system"]),
    "OilPressureDetector":   ("P0", "OIL_SYSTEM_SERVICE",    ["Check oil level","Inspect oil pump","Check for internal leaks","Replace oil filter"]),
    "AirBrakeDetector":      ("P0", "BRAKE_SYSTEM_OVERHAUL", ["Check air compressor","Inspect brake lines","Test primary circuit","Test secondary circuit"]),
    "TyrePressureDetector":  ("P0", "TYRE_REPLACEMENT",      ["Remove damaged tyre","Inspect rim for damage","Fit replacement tyre","Torque wheel nuts"]),
    "BatteryDetector":       ("P0", "ELECTRICAL_INSPECTION", ["Load test battery","Check alternator output","Inspect terminals","Check charging circuit"]),
    "AxleOverloadDetector":  ("P0", "CARGO_REDISTRIBUTION",  ["Weigh vehicle","Redistribute/offload cargo","Inspect suspension","Check axle for stress damage"]),
    "VibrationDetector":     ("P1", "DRIVETRAIN_INSPECTION", ["Check wheel balance","Inspect bearings","Check engine mounts","Road test post-service"]),
    "TurboDetector":         ("P1", "TURBO_SERVICE",         ["Check boost pressure","Inspect intercooler","Check oil feed to turbo","Test actuator"]),
    "FuelLeakDetector":      ("P1", "FUEL_SYSTEM_INSPECTION",["Inspect fuel lines","Check injectors","Pressure test fuel rail","Check tank for damage"]),
    "OverspeedDetector":     ("P1", "DRIVER_COACHING",       ["Review trip data","Driver interview","Log incident","Issue warning notice"]),
    "DriverBehaviorDetector":("P1", "DRIVER_COACHING",       ["Review harsh event log","Driver interview","Issue coaching notice","Flag for monitoring"]),
    "BeltChainSlipDetector": ("P1", "DRIVETRAIN_INSPECTION", ["Inspect drive chain/belt","Check tension","Check sprocket wear","Lubricate chain"]),
    "BrakeWearDetector":     ("P1", "BRAKE_PAD_REPLACEMENT", ["Measure pad thickness","Inspect discs for scoring","Replace pads if <3mm","Bed in new pads"]),
    "AlignmentDetector":     ("P2", "WHEEL_ALIGNMENT",       ["4-wheel alignment check","Adjust toe/camber/caster","Road test","Check tyre wear pattern"]),
    # Round 1 alert types
    "HIGH_ENGINE_TEMP":      ("P0", "ENGINE_INSPECTION",     ["Check coolant level","Inspect thermostat","Test cooling fan","Flush radiator"]),
    "LOW_OIL_PRESSURE":      ("P0", "OIL_SYSTEM_SERVICE",    ["Check oil level","Inspect oil pump","Check for leaks","Replace oil filter"]),
    "ACCIDENT_DETECTED":     ("P0", "ACCIDENT_INSPECTION",   ["Full vehicle inspection","Structural check","Fluid leak check","Document incident"]),
    "OVER_SPEED":            ("P1", "DRIVER_COACHING",       ["Review speed data","Driver interview","Issue warning","Monitor driver"]),
    "LOW_FUEL":              ("P2", "REFUEL",                 ["Refuel vehicle","Check for fuel leaks","Log refuel event"]),
    "LOW_BATTERY":           ("P1", "ELECTRICAL_INSPECTION", ["Load test battery","Check alternator","Inspect terminals"]),
    "LOW_TYRE_FL":           ("P1", "TYRE_INSPECTION",       ["Inspect tyre FL","Check for puncture","Inflate or replace"]),
    "LOW_TYRE_FR":           ("P1", "TYRE_INSPECTION",       ["Inspect tyre FR","Check for puncture","Inflate or replace"]),
    "LOW_TYRE_RL":           ("P1", "TYRE_INSPECTION",       ["Inspect tyre RL","Check for puncture","Inflate or replace"]),
    "LOW_TYRE_RR":           ("P1", "TYRE_INSPECTION",       ["Inspect tyre RR","Check for puncture","Inflate or replace"]),
    "MAINTENANCE_REQUIRED":  ("P1", "GENERAL_INSPECTION",    ["Full vehicle inspection","Check all fluid levels","Inspect tyres","Road test"]),
}

DEFAULT_TICKET = ("P1", "GENERAL_INSPECTION", ["Inspect reported fault", "Road test", "Document findings"])
DUE_BY_DAYS    = {"P0": 0, "P1": 1, "P2": 3}


def create_ticket_from_alert(alert: dict):
    severity = str(alert.get("severity", "")).replace("🚨", "").replace("⚠️", "").strip().upper()
    if severity not in ("CRITICAL", "WARNING"):
        return None

    vehicle_id   = alert.get("vehicle_id", "UNKNOWN")
    vehicle_type = alert.get("vehicle_type", vehicle_id.split("-")[0] if "-" in vehicle_id else "CAR")
    module       = alert.get("module") or alert.get("alert_type", "")
    org_id       = get_org_for_vehicle(vehicle_id) or "UNASSIGNED"

    priority, service_type, checklist_items = ALERT_TO_TICKET.get(module, DEFAULT_TICKET)
    if severity == "CRITICAL" and priority != "P0":
        priority = "P0"

    now       = datetime.utcnow()
    due_days  = DUE_BY_DAYS.get(priority, 1)
    due_by    = now + timedelta(days=due_days) if due_days > 0 else now
    ticket_id = f"TKT-{now.strftime('%Y%m%d%H%M%S')}-{vehicle_id}-{str(uuid.uuid4())[:4].upper()}"
    checklist = [{"item": i, "checked": False} for i in checklist_items]

    # Dedup — skip if same vehicle + service created in last 10 minutes
    recent = now - timedelta(minutes=10)
    if tickets_col.find_one({"vehicle_id": vehicle_id, "service_type": service_type,
                              "status": {"$nin": ["completed"]}, "created_at": {"$gte": recent}}):
        return None

    ticket = {
        "ticket_id": ticket_id, "vehicle_id": vehicle_id, "vehicle_type": vehicle_type,
        "org_id": org_id, "service_type": service_type, "source": "auto",
        "priority": priority, "status": "grounded" if priority == "P0" else "pending",
        "trigger_reason": alert.get("message", f"Auto-detected: {module}"),
        "alert_module": module, "alert_score": alert.get("score"),
        "alert_severity": severity, "active_fault": alert.get("active_fault", ""),
        "created_at": now, "due_by": due_by,
        "approved_at": None, "approved_by": None, "assigned_mechanic_id": None,
        "odometer_at_creation": None, "health_score_at_creation": None,
        "completed_at": None, "service_event_id": None,
        "checklist": checklist, "owner_notes": "",
        "is_delayed": False, "delay_reason": None,
    }
    tickets_col.insert_one(ticket)
    ticket.pop("_id", None)
    return ticket
