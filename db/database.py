"""
db/database.py — MongoDB connection + helper functions
=======================================================
Collections used:
  users                 — all user accounts (owner, mechanic, super_admin, insurance)
  organizations         — fleet orgs, each owns a list of vehicle_ids
  maintenance_tickets   — fault → ticket lifecycle
  service_history       — immutable completed service records
  maintenance_schedule  — rules for km/day intervals per service type
  telemetry_alerts      — raw alerts from Round 2 detection engine
  telemetry             — raw + aggregated telemetry data

  [Round 4]
  tasks                 — jobs to be assigned to vehicles (deliveries, inspections)
  schedules             — task ↔ vehicle assignments with time slots
  vehicle_availability  — computed availability windows per vehicle

Run seed_db.py once to populate users, orgs, and maintenance_schedule.
"""

import os
from datetime import datetime
from pymongo import MongoClient, ASCENDING, DESCENDING
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME   = os.getenv("DB_NAME",   "fleetsentinel")

client = MongoClient(MONGO_URI)
db     = client[DB_NAME]

# ── Collection aliases ────────────────────────────────────────────────────────
collection        = db["telemetry"]
alerts_col        = db["telemetry_alerts"]
users_col         = db["users"]
orgs_col          = db["organizations"]
tickets_col       = db["maintenance_tickets"]
history_col       = db["service_history"]
schedule_col      = db["maintenance_schedule"]

# Round 4
tasks_col         = db["tasks"]
schedules_col     = db["schedules"]
availability_col  = db["vehicle_availability"]

# ── Optional Redis ────────────────────────────────────────────────────────────
try:
    import redis as _redis
    _REDIS_URL   = os.getenv("REDIS_URL", "redis://localhost:6379")
    redis_client = _redis.from_url(_REDIS_URL, decode_responses=True, socket_connect_timeout=2)
    redis_client.ping()
    print("✅ Redis connected")
except Exception as _e:
    redis_client = None
    print(f"⚠️  Redis not available ({_e}) — running without cache (fully functional)")

# ── Indexes ───────────────────────────────────────────────────────────────────
db.users.create_index("user_id",  unique=True)
db.users.create_index("username", unique=True)
db.organizations.create_index("org_id", unique=True)
db.maintenance_tickets.create_index("ticket_id",  unique=True)
db.maintenance_tickets.create_index("vehicle_id")
db.maintenance_tickets.create_index("status")
db.service_history.create_index("event_id",   unique=True)
db.service_history.create_index("vehicle_id")
db.telemetry_alerts.create_index([("vehicle_id", ASCENDING), ("timestamp", DESCENDING)])
db.telemetry.create_index([("vehicle_id", ASCENDING), ("timestamp", DESCENDING)])
db.telemetry.create_index("data_type")

# Round 4
db.tasks.create_index("task_id",      unique=True)
db.tasks.create_index("org_id")
db.tasks.create_index("status")
db.schedules.create_index("schedule_id", unique=True)
db.schedules.create_index("vehicle_id")
db.schedules.create_index("task_id")
db.schedules.create_index([("vehicle_id", ASCENDING), ("start_time", ASCENDING)])
db.vehicle_availability.create_index("vehicle_id", unique=True)


# ── Helper Functions ──────────────────────────────────────────────────────────

def get_vehicles_for_user(user_id: str):
    user = db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        return []
    if user["role"] in ("super_admin", "insurance"):
        return None
    org_id = user.get("org_id")
    if not org_id:
        return []
    org = db.organizations.find_one({"org_id": org_id}, {"_id": 0})
    if not org:
        return []
    return org.get("vehicle_ids", [])


def get_org_for_vehicle(vehicle_id: str) -> str | None:
    org = db.organizations.find_one(
        {"vehicle_ids": vehicle_id},
        {"_id": 0, "org_id": 1}
    )
    return org["org_id"] if org else None


def get_last_service(vehicle_id: str, service_type: str = None) -> dict | None:
    query = {"vehicle_id": vehicle_id}
    if service_type:
        query["service_type"] = service_type
    return db.service_history.find_one(
        query, {"_id": 0}, sort=[("service_date", DESCENDING)]
    )