"""
unified_server.py — FleetSentinel Unified API (All 3 Rounds)
Run: python unified_server.py
Docs: http://localhost:8000/docs
"""
import json, os, uuid
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Optional, List

import bcrypt, uvicorn
from bson import ObjectId
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field

from db.database import (
    collection, alerts_col, users_col, orgs_col,
    tickets_col, history_col, schedule_col,
    tasks_col, schedules_col, availability_col,
    redis_client, get_vehicles_for_user, get_org_for_vehicle
)
from db.alert_ticket_bridge import create_ticket_from_alert
from simulator_bridge import SimulatorBridge

load_dotenv()

app    = FastAPI(title="FleetSentinel Unified API", version="4.0.0")
bridge = SimulatorBridge()
rt_alert_store: deque = deque(maxlen=500)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SECRET_KEY    = os.getenv("JWT_SECRET", "fleetsentinel-secret-key")
ALGORITHM     = "HS256"
TOKEN_TTL     = 480
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

TEMP_LIMITS   = {"SCOOTY":95,"BIKE":100,"CAR":105,"PICKUP":110,"VAN":110,"TRUCK":115,"BUS":118}
SPEED_LIMITS  = {"SCOOTY":60,"BIKE":120,"CAR":140,"PICKUP":130,"VAN":120,"TRUCK":100,"BUS":90}
vehicle_prev_speed = {}; vehicle_idle_seconds = {}

# ── Pydantic ──────────────────────────────────────────────────
class TelemetryInput(BaseModel):
    vehicle_id:str; vehicle_type:str="CAR"; timestamp:Optional[datetime]=None; data_type:str="raw"
    latitude:float=0.0; longitude:float=0.0; heading:float=0.0; gps_signal:float=100.0
    speed:float=Field(...,ge=0,le=400); rpm:float=Field(...,ge=0,le=12000)
    driving_mode:str="unknown"; running_hours:float=Field(...,ge=0); odometer:float=Field(default=0,ge=0)
    engine_temp:float=Field(...,ge=0,le=300); coolant_temp:float=25.0; ambient_temp:float=30.0
    oil_pressure:float=50.0; engine_vibration:float=0.0; turbo_boost:float=0.0; alternator_voltage:float=14.0
    brake_pressure:float=0.0; accelerator_pct:float=0.0; clutch_shifts_per_min:float=0.0
    steering_angle:float=0.0; harsh_braking:bool=False; harsh_acceleration:bool=False
    load_weight_pct:float=0.0; tyre_pressure_fl:float=32.0; tyre_pressure_fr:float=32.0
    tyre_pressure_rl:float=32.0; tyre_pressure_rr:float=32.0
    fuel_level:float=Field(...,ge=0,le=100); battery_level:float=Field(...,ge=0,le=100)
    headwind_speed:float=0.0; driver_safety_score:float=100.0; health_score:float=100.0
    maintenance_required:bool=False; active_fault:str=""; fault_severity:str="NONE"

class CreateTicketBody(BaseModel):
    vehicle_id:str; service_type:str; priority:str="P1"; trigger_reason:str
    due_by:Optional[datetime]=None; checklist:Optional[List[dict]]=[]
class ApproveTicketBody(BaseModel): notes:Optional[str]=""
class AssignTicketBody(BaseModel):  mechanic_id:str
class DelayTicketBody(BaseModel):   delay_reason:str; new_due_by:Optional[datetime]=None
class CompleteTicketBody(BaseModel):
    checklist:List[dict]; notes:str=""; odometer:float
    parts_replaced:Optional[List[str]]=[]; cost_estimate:Optional[float]=None
class LogServiceBody(BaseModel):
    vehicle_id:str; service_type:str; ticket_id:Optional[str]=None
    odometer_at_service:float; checklist:List[dict]=[]; notes:str=""
    parts_replaced:List[str]=[]; cost_estimate:Optional[float]=None

# ── Round 4 Pydantic models ────────────────────────────────────
class CreateTaskBody(BaseModel):
    title: str
    description: str = ""
    org_id: str
    priority: int = Field(default=5, ge=1, le=10)
    required_vehicle_types: List[str] = []
    pickup_lat: float = 0.0
    pickup_lng: float = 0.0
    dropoff_lat: float = 0.0
    dropoff_lng: float = 0.0
    pickup_address: str = ""
    dropoff_address: str = ""
    deadline: Optional[datetime] = None
    estimated_duration_mins: int = 60

class ManualAssignBody(BaseModel):
    vehicle_id: str
    start_time: Optional[datetime] = None
    notes: str = ""

class UpdateScheduleStatus(BaseModel):
    status: str  # in_progress | completed | cancelled
    notes: str = ""

# ── Helpers ───────────────────────────────────────────────────
def serialize(doc):
    if not doc: return {}
    doc["_id"] = str(doc["_id"]) if "_id" in doc else None
    for f in ["timestamp","period_start","period_end","created_at","due_by","approved_at","completed_at","service_date"]:
        if isinstance(doc.get(f), datetime): doc[f] = doc[f].isoformat()
    return doc

def clean(doc):
    if doc: doc.pop("_id", None)
    return doc

def get_storage_layer(dt):
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    diff = now - dt
    if   diff <= timedelta(hours=1):  return "hot",       "raw",    "🔥 HOT STORAGE (per-second)"
    elif diff <= timedelta(days=1):   return "warm",      "minute", "🌡️ WARM STORAGE (per-minute)"
    elif diff <= timedelta(days=3):   return "cold",      "hourly", "❄️ COLD STORAGE (hourly)"
    elif diff <= timedelta(days=365): return "archive",   "daily",  "🧊 ARCHIVE STORAGE (daily)"
    else:                             return "permanent", "yearly", "📦 PERMANENT STORAGE (yearly)"

def verify_password(plain, hashed): return bcrypt.checkpw(plain.encode(), hashed.encode())
def create_token(data):
    p = data.copy(); p["exp"] = datetime.utcnow() + timedelta(minutes=TOKEN_TTL)
    return jwt.encode(p, SECRET_KEY, algorithm=ALGORITHM)
def get_current_user(token:str=Depends(oauth2_scheme)):
    try:
        p = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM]); uid = p.get("user_id")
        if not uid: raise HTTPException(401,"Invalid token")
    except JWTError: raise HTTPException(401,"Invalid or expired token")
    u = users_col.find_one({"user_id":uid},{"_id":0})
    if not u: raise HTTPException(401,"User not found")
    return u
def require_roles(*roles):
    def checker(user=Depends(get_current_user)):
        if user["role"] not in roles: raise HTTPException(403,f"Required roles: {list(roles)}")
        return user
    return checker

# ── Round 1 alert engine ──────────────────────────────────────
def make_alert_doc(vid, vtype, alert_type, severity, message, active_fault="", score=None, module=None, value=None, source="round1"):
    return {
        "vehicle_id": vid, "vehicle_type": vtype, "alert_type": alert_type,
        "module": module or alert_type, "severity": severity, "layer": "CRITICAL" if "critical" in severity.lower() else "ANOMALY",
        "score": score or (85.0 if "critical" in severity.lower() else 50.0),
        "message": message, "value": value, "timestamp": datetime.now(timezone.utc),
        "resolved": False, "source": source, "active_fault": active_fault,
    }

def fire_alert(alert_doc):
    alerts_col.insert_one(alert_doc); alert_doc.pop("_id", None)
    create_ticket_from_alert(alert_doc)
    rt_alert_store.appendleft({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in alert_doc.items()})

def run_alert_checks(data: TelemetryInput):
    vid = data.vehicle_id; vtype = data.vehicle_type.upper()
    snap = {"vehicle_type":vtype,"speed":data.speed,"engine_temp":data.engine_temp,
            "fuel_level":data.fuel_level,"battery_level":data.battery_level,"oil_pressure":data.oil_pressure}
    if data.engine_temp > TEMP_LIMITS.get(vtype, 110):
        fire_alert(make_alert_doc(vid,vtype,"HIGH_ENGINE_TEMP","critical",
            f"🌡️ Engine temp {data.engine_temp}°C exceeds {TEMP_LIMITS.get(vtype,110)}°C"))
    if data.speed > SPEED_LIMITS.get(vtype, 120):
        fire_alert(make_alert_doc(vid,vtype,"OVER_SPEED","warning",
            f"⚡ Speed {data.speed} km/h exceeds {SPEED_LIMITS.get(vtype,120)} km/h"))
    if 0 < data.fuel_level < 10.0:
        fire_alert(make_alert_doc(vid,vtype,"LOW_FUEL","warning",f"⛽ Fuel critically low at {data.fuel_level}%"))
    if data.battery_level < 15.0:
        fire_alert(make_alert_doc(vid,vtype,"LOW_BATTERY","warning",f"🔋 Battery low at {data.battery_level}%"))
    if data.speed == 0:
        vehicle_idle_seconds[vid] = vehicle_idle_seconds.get(vid, 0) + 1
        if vehicle_idle_seconds[vid] == 600:
            fire_alert(make_alert_doc(vid,vtype,"EXTENDED_IDLE","warning","😴 Vehicle idle for over 10 minutes"))
    else:
        vehicle_idle_seconds[vid] = 0
    prev = vehicle_prev_speed.get(vid)
    if prev is not None and prev - data.speed >= 40.0 and data.rpm > 0 and prev > 20:
        fire_alert(make_alert_doc(vid,vtype,"ACCIDENT_DETECTED","critical",
            f"🚨 ACCIDENT! Speed dropped {prev}→{data.speed} km/h"))
    vehicle_prev_speed[vid] = data.speed
    if data.oil_pressure < 20.0:
        fire_alert(make_alert_doc(vid,vtype,"LOW_OIL_PRESSURE","critical",f"🛢️ Oil pressure critically low: {data.oil_pressure} PSI"))
    normal_tyres = {"SCOOTY":(30,28),"BIKE":(32,30),"CAR":(32,32),"PICKUP":(35,38),"VAN":(38,42),"TRUCK":(100,110),"BUS":(100,110)}
    nf,nr = normal_tyres.get(vtype,(32,32))
    for lbl,psi,n in [("FL",data.tyre_pressure_fl,nf),("FR",data.tyre_pressure_fr,nf),("RL",data.tyre_pressure_rl,nr),("RR",data.tyre_pressure_rr,nr)]:
        if psi < n * 0.80:
            fire_alert(make_alert_doc(vid,vtype,f"LOW_TYRE_{lbl}","warning",f"🔧 Tyre {lbl}: {psi:.1f} PSI (normal: {n})"))
    if data.maintenance_required:
        key = f"maint_alerted:{vid}"
        if redis_client is None or not redis_client.get(key):
            fire_alert(make_alert_doc(vid,vtype,"MAINTENANCE_REQUIRED","warning",f"🔧 Health score {data.health_score} — Maintenance required"))
            if redis_client: redis_client.setex(key, 600, "1")

# ── ROUTES ────────────────────────────────────────────────────
@app.get("/")
def root(): return {"message":"FleetSentinel Unified API 🚗","version":"3.0.0","docs":"/docs"}

@app.post("/api/telemetry", status_code=201)
def receive_telemetry(data: TelemetryInput):
    now = data.timestamp or datetime.now(timezone.utc)
    doc = data.dict(); doc["timestamp"] = now; doc["data_type"] = "raw"
    result = collection.insert_one(doc)
    if redis_client:
        cd = {k:(v.isoformat() if isinstance(v,datetime) else v) for k,v in doc.items()}
        cd["_id"] = str(result.inserted_id)
        redis_client.setex(f"vehicle:latest:{data.vehicle_id}", 90, json.dumps(cd))
    run_alert_checks(data)
    check_schedule_delays(data)
    payload_dict = {k:(v.isoformat() if isinstance(v,datetime) else v) for k,v in doc.items()}
    score, r2_alerts = bridge.process(payload_dict)
    for a in r2_alerts:
        sev = str(a.severity.value).replace("🚨","").replace("⚠️","").strip()
        lay = str(a.layer.value).replace("🚨","").replace("⚠️","").strip()
        ad = {"vehicle_id":data.vehicle_id,"vehicle_type":data.vehicle_type,
              "alert_type":a.module,"module":a.module,"severity":sev,"layer":lay,
              "score":round(a.score,1),"message":a.message,
              "value":round(a.value,2) if a.value is not None else None,
              "timestamp":datetime.now(timezone.utc),"resolved":False,"source":"round2","active_fault":data.active_fault}
        alerts_col.insert_one(ad); ad.pop("_id",None)
        create_ticket_from_alert(ad)
        rt_alert_store.appendleft({k:(v.isoformat() if isinstance(v,datetime) else v) for k,v in ad.items()})
    return {"status":"ok","id":str(result.inserted_id),"r2_score":round(score,1),"r2_alerts":len(r2_alerts)}

@app.get("/api/telemetry/{vehicle_id}/latest")
def get_latest(vehicle_id:str):
    if redis_client:
        c = redis_client.get(f"vehicle:latest:{vehicle_id}")
        if c: d=json.loads(c); d["_source"]="redis_cache"; return d
    doc = collection.find_one({"vehicle_id":vehicle_id,"data_type":"raw"},sort=[("timestamp",-1)])
    if not doc: raise HTTPException(404,f"No data for {vehicle_id}")
    r = serialize(doc); r["_source"]="mongodb"; return r

@app.get("/api/telemetry/{vehicle_id}")
def get_telemetry(vehicle_id:str, minutes:int=Query(default=10,ge=1,le=1440)):
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    recs = [serialize(d) for d in collection.find({"vehicle_id":vehicle_id,"data_type":"raw","timestamp":{"$gte":since}},sort=[("timestamp",-1)])]
    if not recs: raise HTTPException(404,f"No data for {vehicle_id} in last {minutes} mins")
    return {"vehicle_id":vehicle_id,"minutes_back":minutes,"total_records":len(recs),"data":recs}

@app.get("/api/telemetry/{vehicle_id}/smart")
def get_smart(vehicle_id:str, selected_datetime:str=Query(...)):
    try: dt=datetime.fromisoformat(selected_datetime)
    except: raise HTTPException(400,"Invalid datetime format")
    _,data_type,label = get_storage_layer(dt)
    if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
    recs = [serialize(d) for d in collection.find({"vehicle_id":vehicle_id,"data_type":data_type,"timestamp":{"$gte":dt,"$lte":datetime.now(timezone.utc)}},sort=[("timestamp",-1)],limit=100)]
    return {"vehicle_id":vehicle_id,"storage_layer":label,"data_type":data_type,"total_records":len(recs),"data":recs}

@app.get("/api/vehicles/summary")
def get_summary():
    pipeline = [{"$match":{"data_type":"raw"}},{"$sort":{"timestamp":-1}},{"$group":{
        "_id":"$vehicle_id","vehicle_type":{"$first":"$vehicle_type"},"speed":{"$first":"$speed"},
        "engine_temp":{"$first":"$engine_temp"},"rpm":{"$first":"$rpm"},"fuel_level":{"$first":"$fuel_level"},
        "battery_level":{"$first":"$battery_level"},"running_hours":{"$first":"$running_hours"},
        "driving_mode":{"$first":"$driving_mode"},"health_score":{"$first":"$health_score"},
        "driver_safety_score":{"$first":"$driver_safety_score"},"maintenance_required":{"$first":"$maintenance_required"},
        "oil_pressure":{"$first":"$oil_pressure"},"latitude":{"$first":"$latitude"},"longitude":{"$first":"$longitude"},
        "last_seen":{"$first":"$timestamp"}}}]
    results = list(collection.aggregate(pipeline))
    return {"total_vehicles":len(results),"vehicles":[{
        "vehicle_id":r["_id"],"vehicle_type":r.get("vehicle_type",""),"speed":r.get("speed",0),
        "engine_temp":r.get("engine_temp",0),"rpm":r.get("rpm",0),"fuel_level":r.get("fuel_level",0),
        "battery_level":r.get("battery_level",0),"running_hours":r.get("running_hours",0),
        "driving_mode":r.get("driving_mode",""),"health_score":r.get("health_score",100),
        "driver_safety_score":r.get("driver_safety_score",100),"maintenance_required":r.get("maintenance_required",False),
        "oil_pressure":r.get("oil_pressure",0),"latitude":r.get("latitude",0),"longitude":r.get("longitude",0)
    } for r in results]}

@app.get("/api/vehicles/locations")
def get_locations():
    pipeline = [{"$match":{"data_type":"raw"}},{"$sort":{"timestamp":-1}},{"$group":{
        "_id":"$vehicle_id","vehicle_type":{"$first":"$vehicle_type"},"latitude":{"$first":"$latitude"},
        "longitude":{"$first":"$longitude"},"speed":{"$first":"$speed"},"health_score":{"$first":"$health_score"},
        "maintenance_required":{"$first":"$maintenance_required"},"driving_mode":{"$first":"$driving_mode"}}}]
    results = list(collection.aggregate(pipeline))
    return {"vehicles":[{"vehicle_id":r["_id"],"vehicle_type":r.get("vehicle_type",""),
        "latitude":r.get("latitude",0),"longitude":r.get("longitude",0),"speed":r.get("speed",0),
        "health_score":r.get("health_score",100),"maintenance_required":r.get("maintenance_required",False),
        "driving_mode":r.get("driving_mode","")} for r in results]}

@app.get("/api/alerts")
def get_alerts(vehicle_id:Optional[str]=None,severity:Optional[str]=None,
               alert_type:Optional[str]=None,unresolved_only:bool=False,limit:int=Query(default=100,le=500)):
    q={}
    if vehicle_id: q["vehicle_id"]=vehicle_id
    if severity:   q["severity"]={"$regex":severity,"$options":"i"}
    if alert_type: q["alert_type"]=alert_type
    if unresolved_only: q["resolved"]=False
    alerts = [serialize(d) for d in alerts_col.find(q,sort=[("timestamp",-1)],limit=limit)]
    return {"total_alerts":len(alerts),"alerts":alerts}

@app.get("/api/alerts/count")
def get_alert_count():
    crit = alerts_col.count_documents({"severity":{"$regex":"critical","$options":"i"},"resolved":False})
    warn = alerts_col.count_documents({"severity":{"$regex":"warning","$options":"i"},"resolved":False})
    return {"critical":crit,"warning":warn,"total":crit+warn}

@app.get("/api/alerts/realtime")
def get_realtime(limit:int=100): return list(rt_alert_store)[:limit]

@app.get("/api/stats")
def get_stats():
    a=list(rt_alert_store)
    return {"total_alerts":len(a),"critical":sum(1 for x in a if "CRITICAL" in str(x.get("severity","")).upper()),
            "warning":sum(1 for x in a if "WARNING" in str(x.get("severity","")).upper()),"vehicles_seen":bridge.vehicle_count()}

@app.patch("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id:str):
    try:
        r=alerts_col.update_one({"_id":ObjectId(alert_id)},{"$set":{"resolved":True,"resolved_at":datetime.now(timezone.utc)}})
        if r.matched_count==0: raise HTTPException(404,"Alert not found")
        return {"status":"resolved"}
    except Exception as e: raise HTTPException(400,str(e))

@app.post("/auth/login")
def login(form:OAuth2PasswordRequestForm=Depends()):
    u=users_col.find_one({"username":form.username})
    if not u or not verify_password(form.password,u["hashed_password"]): raise HTTPException(401,"Invalid credentials")
    if not u.get("is_active"): raise HTTPException(403,"Account disabled")
    users_col.update_one({"user_id":u["user_id"]},{"$set":{"last_login":datetime.utcnow()}})
    token=create_token({"user_id":u["user_id"],"role":u["role"],"org_id":u.get("org_id")})
    return {"access_token":token,"token_type":"bearer","role":u["role"],"org_id":u.get("org_id"),"full_name":u["full_name"]}

@app.get("/api/orgs")
def list_orgs(user=Depends(require_roles("super_admin","insurance"))):
    return {"orgs":list(orgs_col.find({},{"_id":0})),"count":orgs_col.count_documents({})}

@app.get("/api/orgs/{org_id}/vehicles")
def get_org_vehicles(org_id:str,user=Depends(get_current_user)):
    if user["role"] not in ("super_admin","insurance") and user.get("org_id")!=org_id:
        raise HTTPException(403,"Cannot access another org's vehicles")
    org=orgs_col.find_one({"org_id":org_id},{"_id":0})
    if not org: raise HTTPException(404,"Organization not found")
    return org

@app.get("/api/tickets")
def list_tickets(status:Optional[str]=None,priority:Optional[str]=None,vehicle_id:Optional[str]=None,
                 vehicle_type:Optional[str]=None,source:Optional[str]=None,user=Depends(get_current_user)):
    q={}; allowed=get_vehicles_for_user(user["user_id"])
    if allowed is not None: q["vehicle_id"]={"$in":allowed}
    if user["role"]=="mechanic": q["$or"]=[{"assigned_mechanic_id":user["user_id"]},{"assigned_mechanic_id":None}]
    for k,v in [("status",status),("priority",priority),("vehicle_id",vehicle_id),("vehicle_type",vehicle_type),("source",source)]:
        if v: q[k]=v
    tickets=[serialize(t) for t in tickets_col.find(q,{"_id":0}).sort("created_at",-1)]
    counts={s:sum(1 for t in tickets if t["status"]==s) for s in ["grounded","overdue","pending","approved","in_progress","completed"]}
    return {"tickets":tickets,"counts":counts,"total":len(tickets)}

@app.post("/api/tickets")
def create_ticket_manual(body:CreateTicketBody,user=Depends(require_roles("owner","super_admin","mechanic"))):
    allowed=get_vehicles_for_user(user["user_id"])
    if allowed is not None and body.vehicle_id not in allowed: raise HTTPException(403,"Vehicle not in your org")
    tid=f"TKT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{body.vehicle_id}-{str(uuid.uuid4())[:4].upper()}"
    t={"ticket_id":tid,"vehicle_id":body.vehicle_id,"vehicle_type":body.vehicle_id.split("-")[0],
       "org_id":get_org_for_vehicle(body.vehicle_id) or "UNASSIGNED","service_type":body.service_type,
       "source":"manual","priority":body.priority,"status":"grounded" if body.priority=="P0" else "pending",
       "trigger_reason":body.trigger_reason,"alert_id":None,"created_at":datetime.utcnow(),"due_by":body.due_by,
       "approved_at":None,"approved_by":None,"assigned_mechanic_id":None,"odometer_at_creation":None,
       "health_score_at_creation":None,"completed_at":None,"service_event_id":None,
       "checklist":body.checklist or [],"owner_notes":"","is_delayed":False,"delay_reason":None}
    tickets_col.insert_one(t); return clean(t)

@app.patch("/api/tickets/{tid}/approve")
def approve_ticket(tid:str,body:ApproveTicketBody,user=Depends(require_roles("owner","super_admin"))):
    t=tickets_col.find_one({"ticket_id":tid})
    if not t: raise HTTPException(404,"Ticket not found")
    tickets_col.update_one({"ticket_id":tid},{"$set":{"status":"approved","approved_at":datetime.utcnow(),"approved_by":user["user_id"],"owner_notes":body.notes or ""}})
    return {"message":"Ticket approved","ticket_id":tid}

@app.patch("/api/tickets/{tid}/assign")
def assign_ticket(tid:str,body:AssignTicketBody,user=Depends(require_roles("owner","super_admin"))):
    t=tickets_col.find_one({"ticket_id":tid})
    if not t: raise HTTPException(404,"Ticket not found")
    m=users_col.find_one({"user_id":body.mechanic_id,"role":"mechanic"})
    if not m: raise HTTPException(404,"Mechanic not found")
    tickets_col.update_one({"ticket_id":tid},{"$set":{"assigned_mechanic_id":body.mechanic_id,"status":"in_progress"}})
    return {"message":f"Assigned to {m['full_name']}","ticket_id":tid}

@app.patch("/api/tickets/{tid}/delay")
def delay_ticket(tid:str,body:DelayTicketBody,user=Depends(require_roles("owner","super_admin"))):
    t=tickets_col.find_one({"ticket_id":tid})
    if not t: raise HTTPException(404,"Ticket not found")
    if t["priority"]=="P0": raise HTTPException(400,"P0 tickets cannot be delayed")
    upd={"is_delayed":True,"delay_reason":body.delay_reason,"status":"pending"}
    if body.new_due_by: upd["due_by"]=body.new_due_by
    tickets_col.update_one({"ticket_id":tid},{"$set":upd})
    return {"message":"Ticket delayed","ticket_id":tid}

@app.patch("/api/tickets/{tid}/complete")
def complete_ticket(tid:str,body:CompleteTicketBody,user=Depends(require_roles("mechanic","super_admin"))):
    t=tickets_col.find_one({"ticket_id":tid})
    if not t: raise HTTPException(404,"Ticket not found")
    now=datetime.utcnow(); vtype=t["vehicle_id"].split("-")[0]
    rule=schedule_col.find_one({"service_type":t["service_type"],"vehicle_types":vtype})
    nkm=ndt=None
    if rule:
        if rule.get("km_interval"):   nkm=body.odometer+rule["km_interval"]
        if rule.get("days_interval"): ndt=now+timedelta(days=rule["days_interval"])
    eid=f"SVC-{now.strftime('%Y%m%d%H%M%S')}-{t['vehicle_id']}"
    sr={"event_id":eid,"vehicle_id":t["vehicle_id"],"vehicle_type":t["vehicle_type"],"org_id":t["org_id"],
        "ticket_id":tid,"service_type":t["service_type"],"mechanic_id":user["user_id"],"mechanic_name":user["full_name"],
        "odometer_at_service":body.odometer,"service_date":now,"checklist":body.checklist,"notes":body.notes,
        "cost_estimate":body.cost_estimate,"parts_replaced":body.parts_replaced,
        "next_service_due_km":nkm,"next_service_due_date":ndt,"created_at":now}
    history_col.insert_one(sr)
    tickets_col.update_one({"ticket_id":tid},{"$set":{"status":"completed","completed_at":now,"service_event_id":eid,"checklist":body.checklist}})
    return {"message":"Ticket completed","ticket_id":tid,"service_event_id":eid,"next_service":{"km":nkm,"date":ndt}}

@app.get("/api/history/{vehicle_id}")
def get_service_history(vehicle_id:str,user=Depends(get_current_user)):
    allowed=get_vehicles_for_user(user["user_id"])
    if allowed is not None and vehicle_id not in allowed: raise HTTPException(403,"Vehicle not in your org")
    h=[serialize(d) for d in history_col.find({"vehicle_id":vehicle_id},{"_id":0}).sort("service_date",-1)]
    return {"vehicle_id":vehicle_id,"history":h,"total_services":len(h)}

@app.post("/api/history")
def log_service_manually(body:LogServiceBody,user=Depends(require_roles("mechanic","super_admin"))):
    now=datetime.utcnow(); eid=f"SVC-MANUAL-{now.strftime('%Y%m%d%H%M%S')}-{body.vehicle_id}"
    r={"event_id":eid,"vehicle_id":body.vehicle_id,"vehicle_type":body.vehicle_id.split("-")[0],
       "org_id":get_org_for_vehicle(body.vehicle_id) or "UNASSIGNED","ticket_id":body.ticket_id,
       "service_type":body.service_type,"mechanic_id":user["user_id"],"mechanic_name":user["full_name"],
       "odometer_at_service":body.odometer_at_service,"service_date":now,"checklist":body.checklist,
       "notes":body.notes,"cost_estimate":body.cost_estimate,"parts_replaced":body.parts_replaced,
       "next_service_due_km":None,"next_service_due_date":None,"created_at":now}
    history_col.insert_one(r); return clean(r)

@app.get("/api/audit/{vehicle_id}")
def get_audit(vehicle_id:str,user=Depends(require_roles("insurance","super_admin"))):
    history=[serialize(d) for d in history_col.find({"vehicle_id":vehicle_id},{"_id":0}).sort("service_date",-1)]
    alerts=[serialize(d) for d in alerts_col.find({"vehicle_id":vehicle_id},{"_id":0}).sort("timestamp",-1).limit(200)]
    tickets=[serialize(d) for d in tickets_col.find({"vehicle_id":vehicle_id},{"_id":0}).sort("created_at",-1)]
    critical_types={"HIGH_ENGINE_TEMP","LOW_OIL_PRESSURE","ACCIDENT_DETECTED","OilPressureDetector","EngineTempDetector","AirBrakeDetector","BatteryDetector"}
    flags=[]
    for a in alerts:
        if a.get("alert_type") not in critical_types and a.get("module") not in critical_types: continue
        at=a.get("timestamp")
        if not at: continue
        if isinstance(at,str):
            try: at=datetime.fromisoformat(at)
            except: continue
        linked=next((t for t in tickets if t.get("alert_module")==a.get("module")),None)
        if not linked:
            age=(datetime.utcnow()-at.replace(tzinfo=None)).days
            if age>=2: flags.append({"type":"NO_TICKET_CREATED","severity":"HIGH","days_ignored":age,"description":f"Alert fired {age} days ago — no ticket created."})
        else:
            ca=linked.get("created_at"); ap=linked.get("approved_at")
            if ca and not ap:
                if isinstance(ca,str):
                    try: ca=datetime.fromisoformat(ca)
                    except: ca=None
                if ca:
                    pd=(datetime.utcnow()-ca.replace(tzinfo=None)).days
                    if pd>=7: flags.append({"type":"TICKET_NOT_APPROVED","severity":"MEDIUM","ticket_id":linked["ticket_id"],"pending_days":pd,"description":f"Ticket sat unapproved for {pd} days."})
    lvl="HIGH" if any(f["severity"]=="HIGH" for f in flags) else "MEDIUM" if any(f["severity"]=="MEDIUM" for f in flags) else "CLEAR"
    return {"vehicle_id":vehicle_id,"negligence_level":lvl,"negligence_flags":flags,
            "service_history":history,"alerts_total":len(alerts),"alerts":alerts[:50],"tickets":tickets,"total_services":len(history)}

@app.get("/api/stats/owner")
def owner_stats(user=Depends(require_roles("owner","super_admin"))):
    allowed=get_vehicles_for_user(user["user_id"]); vf={"vehicle_id":{"$in":allowed}} if allowed else {}
    tickets=[serialize(t) for t in tickets_col.find({**vf,"status":{"$ne":"completed"}},{"_id":0})]
    grounded=[t for t in tickets if t["status"]=="grounded"]; overdue=[t for t in tickets if t["status"]=="overdue"]
    return {"summary":{"grounded_count":len(grounded),"overdue_count":len(overdue),"total_open":len(tickets),
                        "estimated_cost_inr":sum(t.get("cost_estimate") or 0 for t in tickets)},
            "grounded_vehicles":[{"vehicle_id":t["vehicle_id"],"reason":t["trigger_reason"],"since":t["created_at"]} for t in grounded],
            "kanban":{"grounded":grounded,"overdue":overdue,
                      "pending":[t for t in tickets if t["status"]=="pending"],
                      "in_progress":[t for t in tickets if t["status"]=="in_progress"]}}

@app.get("/api/stats/mechanic")
def mechanic_stats(user=Depends(require_roles("mechanic","super_admin"))):
    allowed=get_vehicles_for_user(user["user_id"]); vf={"vehicle_id":{"$in":allowed}} if allowed else {}
    my=[serialize(t) for t in tickets_col.find({**vf,"assigned_mechanic_id":user["user_id"],"status":{"$ne":"completed"}},{"_id":0}).sort("due_by",1)]
    un=[serialize(t) for t in tickets_col.find({**vf,"assigned_mechanic_id":None,"status":{"$in":["approved","pending"]}},{"_id":0}).sort("priority",1)]
    return {"mechanic":user["full_name"],"my_tickets":my,"unassigned":un,
            "counts":{"assigned":len(my),"unassigned":len(un)}}

@app.get("/api/mechanics")
def list_mechanics(user=Depends(require_roles("owner","super_admin"))):
    return {"mechanics":list(users_col.find({"role":"mechanic","is_active":True},{"_id":0,"hashed_password":0}))}

# ════════════════════════════════════════════════════════════════
# ROUND 4 — Fleet Governance & Priority Scheduling
# ════════════════════════════════════════════════════════════════

import math

# ── Scoring weights ───────────────────────────────────────────
W_PRIORITY = 50   # task urgency (1–10 scale)
W_DISTANCE = 10   # km to pickup (penalty)
W_HEALTH   = 20   # vehicle health score (0–100)
W_FUEL     = 15   # fuel level % (0–100)
W_TICKETS  = 25   # active ticket count (penalty)


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance in km between two GPS coords."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _is_vehicle_blocked(vehicle_id: str) -> tuple[bool, str]:
    """Returns (blocked, reason). Grounded ticket or overlapping schedule."""
    grounded = tickets_col.find_one({
        "vehicle_id": vehicle_id,
        "status": {"$in": ["grounded", "in_progress"]}
    })
    if grounded:
        return True, f"Grounded/in-progress ticket: {grounded['ticket_id']}"
    return False, ""


def _is_vehicle_scheduled(vehicle_id: str, start: datetime, end: datetime) -> bool:
    """True if vehicle already has a schedule overlapping the window."""
    conflict = schedules_col.find_one({
        "vehicle_id": vehicle_id,
        "status": {"$in": ["scheduled", "in_progress"]},
        "$or": [
            {"start_time": {"$lt": end},   "end_time": {"$gt": start}},
        ]
    })
    return conflict is not None


def score_vehicle(vehicle_snapshot: dict, task: dict, start: datetime, end: datetime) -> float | None:
    """
    Compute priority score for a vehicle against a task.
    Returns None if vehicle is ineligible.
    """
    vid   = vehicle_snapshot["vehicle_id"]
    vtype = vehicle_snapshot.get("vehicle_type", "")

    # Hard filters
    required = task.get("required_vehicle_types", [])
    if required and vtype not in required:
        return None

    blocked, _ = _is_vehicle_blocked(vid)
    if blocked:
        return None

    if _is_vehicle_scheduled(vid, start, end):
        return None

    # Inputs
    health   = float(vehicle_snapshot.get("health_score",   100))
    fuel     = float(vehicle_snapshot.get("fuel_level",     100))
    vlat     = float(vehicle_snapshot.get("latitude",       0))
    vlng     = float(vehicle_snapshot.get("longitude",      0))
    priority = int(task.get("priority", 5))
    plat     = float(task.get("pickup_lat", 0))
    plng     = float(task.get("pickup_lng", 0))

    dist_km  = _haversine_km(vlat, vlng, plat, plng) if (vlat or vlng) else 50.0

    # Count active (non-completed) tickets
    active_tickets = tickets_col.count_documents({
        "vehicle_id": vid,
        "status": {"$nin": ["completed"]}
    })

    score = (
        (priority * W_PRIORITY)
        - (dist_km  * W_DISTANCE)
        + (health   * W_HEALTH  / 100 * 100)   # normalise to 0-100 range contribution
        + (fuel     * W_FUEL    / 100 * 100)
        - (active_tickets * W_TICKETS)
    )
    return round(score, 2)


def _get_fleet_snapshot(org_id: str | None) -> list[dict]:
    """Latest telemetry per vehicle, optionally filtered by org."""
    pipeline = [
        {"$match": {"data_type": "raw"}},
        {"$sort":  {"timestamp": -1}},
        {"$group": {
            "_id":          "$vehicle_id",
            "vehicle_type": {"$first": "$vehicle_type"},
            "speed":        {"$first": "$speed"},
            "health_score": {"$first": "$health_score"},
            "fuel_level":   {"$first": "$fuel_level"},
            "latitude":     {"$first": "$latitude"},
            "longitude":    {"$first": "$longitude"},
        }}
    ]
    results = list(collection.aggregate(pipeline))
    snapshots = [{"vehicle_id": r["_id"], **{k: r[k] for k in r if k != "_id"}} for r in results]

    if org_id:
        org = orgs_col.find_one({"org_id": org_id}, {"_id": 0, "vehicle_ids": 1})
        allowed = set(org.get("vehicle_ids", [])) if org else set()
        snapshots = [s for s in snapshots if s["vehicle_id"] in allowed]

    return snapshots


# ── Task Routes ───────────────────────────────────────────────

@app.post("/api/tasks", status_code=201)
def create_task(body: CreateTaskBody, user=Depends(require_roles("owner", "super_admin"))):
    # Owners can only create tasks for their own org
    if user["role"] == "owner" and user.get("org_id") != body.org_id:
        raise HTTPException(403, "Cannot create tasks for another org")

    now     = datetime.now(timezone.utc)
    task_id = f"TASK-{now.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:6].upper()}"
    task = {
        "task_id":                 task_id,
        "org_id":                  body.org_id,
        "title":                   body.title,
        "description":             body.description,
        "priority":                body.priority,
        "required_vehicle_types":  body.required_vehicle_types,
        "pickup_lat":              body.pickup_lat,
        "pickup_lng":              body.pickup_lng,
        "dropoff_lat":             body.dropoff_lat,
        "dropoff_lng":             body.dropoff_lng,
        "pickup_address":          body.pickup_address,
        "dropoff_address":         body.dropoff_address,
        "deadline":                body.deadline,
        "estimated_duration_mins": body.estimated_duration_mins,
        "status":                  "open",          # open | assigned | in_progress | completed | cancelled
        "assigned_vehicle_id":     None,
        "schedule_id":             None,
        "created_by":              user["user_id"],
        "created_at":              now,
        "auto_assigned":           False,
    }
    tasks_col.insert_one(task)
    task.pop("_id", None)
    for f in ["deadline", "created_at"]:
        if isinstance(task.get(f), datetime):
            task[f] = task[f].isoformat()
    return task


@app.get("/api/tasks")
def list_tasks(
    status: Optional[str] = None,
    org_id: Optional[str] = None,
    user=Depends(get_current_user)
):
    q = {}
    if user["role"] == "owner":
        q["org_id"] = user["org_id"]
    elif org_id:
        q["org_id"] = org_id

    if status:
        q["status"] = status

    tasks = []
    for t in tasks_col.find(q, {"_id": 0}).sort("created_at", -1):
        for f in ["deadline", "created_at"]:
            if isinstance(t.get(f), datetime):
                t[f] = t[f].isoformat()
        tasks.append(t)
    return {"tasks": tasks, "total": len(tasks)}


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str, user=Depends(get_current_user)):
    t = tasks_col.find_one({"task_id": task_id}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Task not found")
    if user["role"] == "owner" and t.get("org_id") != user.get("org_id"):
        raise HTTPException(403, "Cannot access another org's task")
    for f in ["deadline", "created_at"]:
        if isinstance(t.get(f), datetime):
            t[f] = t[f].isoformat()
    return t


@app.post("/api/tasks/{task_id}/auto-assign")
def auto_assign_task(task_id: str, user=Depends(require_roles("owner", "super_admin"))):
    task = tasks_col.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(404, "Task not found")
    if task["status"] not in ("open",):
        raise HTTPException(400, f"Task is already '{task['status']}' — cannot auto-assign")

    now      = datetime.now(timezone.utc)
    dur_mins = task.get("estimated_duration_mins", 60)
    start    = now
    end      = now + timedelta(minutes=dur_mins)

    snapshots = _get_fleet_snapshot(task.get("org_id"))
    if not snapshots:
        raise HTTPException(503, "No telemetry data available to score vehicles")

    scored = []
    for snap in snapshots:
        s = score_vehicle(snap, task, start, end)
        if s is not None:
            scored.append((s, snap))

    if not scored:
        raise HTTPException(409, "No eligible vehicles found — all are grounded, scheduled, or wrong type")

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best_snap = scored[0]
    vehicle_id = best_snap["vehicle_id"]

    # Create schedule
    sched_id = f"SCH-{now.strftime('%Y%m%d%H%M%S')}-{vehicle_id}-{str(uuid.uuid4())[:4].upper()}"
    schedule = {
        "schedule_id":   sched_id,
        "task_id":       task_id,
        "vehicle_id":    vehicle_id,
        "vehicle_type":  best_snap.get("vehicle_type", ""),
        "org_id":        task.get("org_id"),
        "start_time":    start,
        "end_time":      end,
        "status":        "scheduled",
        "auto_assigned": True,
        "score_at_assignment": best_score,
        "created_by":    user["user_id"],
        "created_at":    now,
        "notes":         "",
    }
    schedules_col.insert_one(schedule)
    schedule.pop("_id", None)

    # Update task
    tasks_col.update_one({"task_id": task_id}, {"$set": {
        "status":              "assigned",
        "assigned_vehicle_id": vehicle_id,
        "schedule_id":         sched_id,
        "auto_assigned":       True,
    }})

    # Snapshot top 5 candidates for transparency
    candidates = [
        {"vehicle_id": s["vehicle_id"], "score": sc,
         "health": s.get("health_score"), "fuel": s.get("fuel_level")}
        for sc, s in scored[:5]
    ]

    for f in ["start_time", "end_time", "created_at"]:
        if isinstance(schedule.get(f), datetime):
            schedule[f] = schedule[f].isoformat()

    return {
        "message":       f"Auto-assigned to {vehicle_id}",
        "schedule":      schedule,
        "score":         best_score,
        "top_candidates": candidates,
    }


@app.post("/api/tasks/{task_id}/assign")
def manual_assign_task(task_id: str, body: ManualAssignBody, user=Depends(require_roles("owner", "super_admin"))):
    task = tasks_col.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(404, "Task not found")
    if task["status"] not in ("open",):
        raise HTTPException(400, f"Task is already '{task['status']}'")

    blocked, reason = _is_vehicle_blocked(body.vehicle_id)
    if blocked:
        raise HTTPException(409, f"Vehicle blocked: {reason}")

    now      = datetime.now(timezone.utc)
    start    = body.start_time or now
    dur_mins = task.get("estimated_duration_mins", 60)
    end      = start + timedelta(minutes=dur_mins)

    if _is_vehicle_scheduled(body.vehicle_id, start, end):
        raise HTTPException(409, "Vehicle already has a conflicting schedule in this time window")

    sched_id = f"SCH-{now.strftime('%Y%m%d%H%M%S')}-{body.vehicle_id}-{str(uuid.uuid4())[:4].upper()}"
    schedule = {
        "schedule_id":   sched_id,
        "task_id":       task_id,
        "vehicle_id":    body.vehicle_id,
        "org_id":        task.get("org_id"),
        "start_time":    start,
        "end_time":      end,
        "status":        "scheduled",
        "auto_assigned": False,
        "score_at_assignment": None,
        "created_by":    user["user_id"],
        "created_at":    now,
        "notes":         body.notes,
    }
    schedules_col.insert_one(schedule)
    schedule.pop("_id", None)

    tasks_col.update_one({"task_id": task_id}, {"$set": {
        "status":              "assigned",
        "assigned_vehicle_id": body.vehicle_id,
        "schedule_id":         sched_id,
        "auto_assigned":       False,
    }})

    for f in ["start_time", "end_time", "created_at"]:
        if isinstance(schedule.get(f), datetime):
            schedule[f] = schedule[f].isoformat()

    return {"message": f"Manually assigned to {body.vehicle_id}", "schedule": schedule}


# ── Schedule Routes ───────────────────────────────────────────

@app.get("/api/schedules")
def list_schedules(
    vehicle_id: Optional[str] = None,
    org_id:     Optional[str] = None,
    status:     Optional[str] = None,
    user=Depends(get_current_user)
):
    q = {}
    if user["role"] == "owner":
        q["org_id"] = user["org_id"]
    elif org_id:
        q["org_id"] = org_id
    if vehicle_id: q["vehicle_id"] = vehicle_id
    if status:     q["status"]     = status

    scheds = []
    for s in schedules_col.find(q, {"_id": 0}).sort("start_time", -1).limit(200):
        for f in ["start_time", "end_time", "created_at"]:
            if isinstance(s.get(f), datetime):
                s[f] = s[f].isoformat()
        scheds.append(s)
    return {"schedules": scheds, "total": len(scheds)}


@app.patch("/api/schedules/{schedule_id}/status")
def update_schedule_status(schedule_id: str, body: UpdateScheduleStatus, user=Depends(get_current_user)):
    s = schedules_col.find_one({"schedule_id": schedule_id})
    if not s:
        raise HTTPException(404, "Schedule not found")

    allowed_transitions = {
        "scheduled":   ["in_progress", "cancelled"],
        "in_progress": ["completed",   "cancelled"],
    }
    current = s.get("status", "")
    if body.status not in allowed_transitions.get(current, []):
        raise HTTPException(400, f"Cannot transition '{current}' → '{body.status}'")

    now = datetime.now(timezone.utc)
    schedules_col.update_one({"schedule_id": schedule_id}, {"$set": {
        "status":     body.status,
        "notes":      body.notes,
        "updated_at": now,
    }})

    # Mirror status to task
    task_status_map = {"in_progress": "in_progress", "completed": "completed", "cancelled": "open"}
    new_task_status = task_status_map.get(body.status)
    if new_task_status:
        upd = {"status": new_task_status}
        if body.status == "cancelled":
            upd["assigned_vehicle_id"] = None
            upd["schedule_id"]         = None
        tasks_col.update_one({"task_id": s["task_id"]}, {"$set": upd})

    return {"message": f"Schedule updated to '{body.status}'", "schedule_id": schedule_id}


# ── Availability & Scoring Routes ─────────────────────────────

@app.get("/api/fleet/availability")
def fleet_availability(org_id: Optional[str] = None, user=Depends(get_current_user)):
    """Returns availability status for every vehicle in the org."""
    if user["role"] == "owner":
        org_id = user["org_id"]

    snapshots = _get_fleet_snapshot(org_id)
    result    = []
    now       = datetime.now(timezone.utc)

    for snap in snapshots:
        vid     = snap["vehicle_id"]
        blocked, reason = _is_vehicle_blocked(vid)

        # Check active schedule
        active_sched = schedules_col.find_one({
            "vehicle_id": vid,
            "status":     {"$in": ["scheduled", "in_progress"]},
            "start_time": {"$lte": now},
            "end_time":   {"$gte": now},
        }, {"_id": 0})

        if blocked:
            availability = "unavailable"
            blocking_reason = reason
        elif active_sched:
            availability = "scheduled"
            blocking_reason = f"On task: {active_sched['task_id']}"
        else:
            availability = "available"
            blocking_reason = ""

        result.append({
            "vehicle_id":      vid,
            "vehicle_type":    snap.get("vehicle_type", ""),
            "health_score":    snap.get("health_score", 100),
            "fuel_level":      snap.get("fuel_level",   100),
            "speed":           snap.get("speed",        0),
            "availability":    availability,
            "blocking_reason": blocking_reason,
            "active_task":     active_sched.get("task_id") if active_sched else None,
        })

    summary = {
        "available":   sum(1 for r in result if r["availability"] == "available"),
        "scheduled":   sum(1 for r in result if r["availability"] == "scheduled"),
        "unavailable": sum(1 for r in result if r["availability"] == "unavailable"),
    }
    return {"vehicles": result, "summary": summary, "total": len(result)}


@app.get("/api/vehicles/{vehicle_id}/availability")
def vehicle_availability(vehicle_id: str, user=Depends(get_current_user)):
    blocked, reason = _is_vehicle_blocked(vehicle_id)
    now = datetime.now(timezone.utc)
    upcoming = [
        {**{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in s.items() if k != "_id"}}
        for s in schedules_col.find({
            "vehicle_id": vehicle_id,
            "status":     {"$in": ["scheduled", "in_progress"]},
            "end_time":   {"$gte": now},
        }, {"_id": 0}).sort("start_time", 1).limit(10)
    ]
    return {
        "vehicle_id":       vehicle_id,
        "is_blocked":       blocked,
        "blocking_reason":  reason,
        "upcoming_schedules": upcoming,
    }


@app.get("/api/tasks/{task_id}/score-vehicles")
def score_vehicles_for_task(task_id: str, user=Depends(require_roles("owner", "super_admin"))):
    """Preview scores for all eligible vehicles for a task — before committing."""
    task = tasks_col.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(404, "Task not found")

    now      = datetime.now(timezone.utc)
    dur_mins = task.get("estimated_duration_mins", 60)
    start    = now
    end      = now + timedelta(minutes=dur_mins)

    snapshots = _get_fleet_snapshot(task.get("org_id"))
    scored    = []
    skipped   = []

    for snap in snapshots:
        s = score_vehicle(snap, task, start, end)
        if s is not None:
            scored.append({
                "vehicle_id":   snap["vehicle_id"],
                "vehicle_type": snap.get("vehicle_type"),
                "health_score": snap.get("health_score"),
                "fuel_level":   snap.get("fuel_level"),
                "speed":        snap.get("speed"),
                "score":        s,
            })
        else:
            blocked, reason = _is_vehicle_blocked(snap["vehicle_id"])
            skipped.append({
                "vehicle_id": snap["vehicle_id"],
                "reason":     reason or "type mismatch or scheduling conflict",
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return {
        "task_id":        task_id,
        "eligible_count": len(scored),
        "skipped_count":  len(skipped),
        "ranked":         scored,
        "skipped":        skipped,
    }


# ── Dynamic rescheduling hook (called from receive_telemetry) ─
def check_schedule_delays(data: TelemetryInput):
    """If vehicle is idle mid-schedule, flag the schedule as delayed."""
    idle_secs = vehicle_idle_seconds.get(data.vehicle_id, 0)
    if idle_secs < 600:   # only act after 10 min idle
        return
    now = datetime.now(timezone.utc)
    active = schedules_col.find_one({
        "vehicle_id": data.vehicle_id,
        "status":     "in_progress",
        "end_time":   {"$gte": now},
    })
    if not active:
        return
    # Push end_time by 15 minutes and flag
    new_end = active["end_time"] + timedelta(minutes=15)
    schedules_col.update_one(
        {"schedule_id": active["schedule_id"]},
        {"$set": {"end_time": new_end, "delayed": True, "delay_reason": "Vehicle idle >10 min"}}
    )


if __name__=="__main__":
    print("="*60)
    print("  FleetSentinel Unified API — Rounds 1-4")
    print("  Docs: http://localhost:8000/docs")
    print("="*60)
    uvicorn.run(app, host="0.0.0.0", port=8000)
    