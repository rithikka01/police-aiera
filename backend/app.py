# backend/app.py
import os, math, time
from flask import Flask, jsonify, request
from flask_cors import CORS
from sqlalchemy import create_engine, Column, Integer, String, Float, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# --- setup ---
load_dotenv()
app = Flask(__name__)
CORS(app)

# --- Database setup (SQLite) ---
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///aiera.db")
engine = create_engine(DATABASE_URL, echo=False)
Base = declarative_base()
Session = sessionmaker(bind=engine)
session = Session()

# --- Models ---
class Unit(Base):
    __tablename__ = "units"
    id = Column(String, primary_key=True)
    callsign = Column(String)
    status = Column(String)
    lat = Column(Float)
    lng = Column(Float)

class Incident(Base):
    __tablename__ = "incidents"
    id = Column(Integer, primary_key=True, autoincrement=True)
    text = Column(Text)
    type = Column(String)
    severity = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    address = Column(String)
    status = Column(String)
    assigned_unit = Column(String)
    created_at = Column(Float)

Base.metadata.create_all(engine)

# --- Helpers ---
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dlmb/2)**2
    return 2*R*math.asin(math.sqrt(a))

# --- Routes ---
@app.get("/")
def home():
    return jsonify({
        "message": "🚓 AI Emergency Response (SQL Version)",
        "routes": ["/health","/units","/units/seed","/incidents","/dispatch"]
    })

@app.get("/health")
def health():
    try:
        session.execute("SELECT 1")
        return jsonify({"ok": True, "message": "Database connected ✅"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.get("/units")
def get_units():
    all_units = session.query(Unit).all()
    return jsonify([{
        "id": u.id, "callsign": u.callsign, "status": u.status, "lat": u.lat, "lng": u.lng
    } for u in all_units])

@app.post("/units/seed")
def seed_units():
    session.query(Unit).delete()
    sample = [
        Unit(id="U1", callsign="Car-1", status="free", lat=12.990, lng=80.230),
        Unit(id="U2", callsign="Car-2", status="free", lat=12.995, lng=80.205),
        Unit(id="U3", callsign="Bike-3", status="free", lat=13.005, lng=80.220),
    ]
    session.add_all(sample)
    session.commit()
    return jsonify({"ok": True, "count": len(sample)})

@app.post("/incidents")
def add_incident():
    b = request.get_json()
    new_inc = Incident(
        text=b.get("text",""), type=b.get("type","unknown"), severity=b.get("severity","medium"),
        lat=b.get("lat"), lng=b.get("lng"), address=b.get("address"),
        status="new", assigned_unit=None, created_at=time.time()
    )
    session.add(new_inc)
    session.commit()
    return jsonify({"ok": True, "id": new_inc.id}), 201

@app.get("/incidents")
def get_incidents():
    all_inc = session.query(Incident).all()
    return jsonify([{
        "id": i.id, "text": i.text, "type": i.type, "severity": i.severity,
        "lat": i.lat, "lng": i.lng, "address": i.address,
        "status": i.status, "assigned_unit": i.assigned_unit
    } for i in all_inc])

@app.post("/dispatch")
def assign_unit():
    b = request.get_json()
    inc = session.query(Incident).get(b.get("incident_id"))
    if not inc: return jsonify({"ok": False, "msg": "incident not found"}), 404

    free_units = session.query(Unit).filter_by(status="free").all()
    if not free_units:
        return jsonify({"ok": False, "msg": "no free units"}), 400

    best = min(free_units, key=lambda u: haversine_km(inc.lat, inc.lng, u.lat, u.lng))
    best.status = "busy"
    inc.status = "assigned"
    inc.assigned_unit = best.id
    session.commit()
    return jsonify({"ok": True, "assigned": best.id})

if __name__ == "__main__":
    app.run(port=5000, debug=True)
