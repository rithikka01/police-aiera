import os, math, time
import certifi
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from dotenv import load_dotenv

# --- Setup ---
load_dotenv()
app = Flask(__name__)
CORS(app)

# --- Mongo (with SSL fix) ---
MONGO_URI = os.getenv("MONGO_URI")

client = MongoClient(
    MONGO_URI,
    tls=True,                        # Enable SSL/TLS
    tlsCAFile=certifi.where(),       # Use trusted CA certificates
    serverSelectionTimeoutMS=30000   # Wait up to 30s for connection
)

db = client["aiera"]
incidents = db["incidents"]
units = db["units"]

# --- Helper Functions ---
def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate distance in kilometers between two lat/lng points."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2)**2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2)**2
    return 2 * R * math.asin(math.sqrt(a))

def req_json():
    return request.get_json(silent=True) or {}

# --- Routes ---
@app.get("/")
def home():
    return jsonify({
        "message": "🚓 AI Emergency Response Assistant is running!",
        "routes": [
            "/health",
            "/units (GET)",
            "/units/seed (POST)",
            "/incidents (GET, POST)",
            "/dispatch/assign (POST)"
        ]
    })

@app.get("/health")
def health():
    """Check MongoDB connection health."""
    try:
        client.server_info()  # Will throw error if MongoDB isn’t reachable
        return jsonify({"ok": True, "message": "Database connected ✅"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

# ---- Units ----
@app.get("/units")
def list_units():
    return jsonify(list(units.find({}, {"_id": 0})))

@app.post("/units/seed")
def seed_units():
    sample = [
        {"id": "U1", "callsign": "Car-1", "status": "free", "location": {"lat": 12.990, "lng": 80.230}},
        {"id": "U2", "callsign": "Car-2", "status": "free", "location": {"lat": 12.995, "lng": 80.205}},
        {"id": "U3", "callsign": "Bike-3", "status": "free", "location": {"lat": 13.005, "lng": 80.220}}
    ]
    units.delete_many({})
    units.insert_many(sample)
    return jsonify({"ok": True, "count": len(sample)})

# ---- Incidents ----
@app.post("/incidents")
def add_incident():
    b = req_json()
    loc = {"lat": b.get("lat"), "lng": b.get("lng"), "address": b.get("address")}
    doc = {
        "text": b.get("text", ""),
        "type": b.get("type", "unknown"),
        "severity": b.get("severity", "medium"),
        "location": loc,
        "status": "new",
        "assigned_units": [],
        "created_at": time.time(),
        "timeline": [{"t": time.time(), "event": "created"}]
    }
    _id = incidents.insert_one(doc).inserted_id
    return jsonify({"ok": True, "incident_id": str(_id)}), 201

@app.get("/incidents")
def get_incidents():
    return jsonify(list(incidents.find({}, {"_id": 0})))

# ---- Dispatch (find nearest free unit) ----
@app.post("/dispatch/assign")
def dispatch_assign():
    from bson import ObjectId
    b = req_json()
    inc = incidents.find_one({"_id": ObjectId(b.get("incident_id", ""))})
    if not inc:
        return jsonify({"ok": False, "msg": "incident not found"}), 404

    loc = inc.get("location") or {}
    if loc.get("lat") is None or loc.get("lng") is None:
        return jsonify({"ok": False, "msg": "incident missing lat/lng"}), 400

    free = list(units.find({"status": "free"}, {"_id": 0}))
    if not free:
        return jsonify({"ok": False, "msg": "no free units"}), 400

    tx, ty = float(loc["lat"]), float(loc["lng"])
    best = min(free, key=lambda u: haversine_km(tx, ty, float(u["location"]["lat"]), float(u["location"]["lng"])))

    incidents.update_one({"_id": inc["_id"]}, {
        "$set": {"status": "assigned", "assigned_units": [best["id"]]},
        "$push": {"timeline": {"t": time.time(), "event": f"assigned {best['id']}"}}
    })
    units.update_one({"id": best["id"]}, {"$set": {"status": "busy"}})

    return jsonify({"ok": True, "assigned": best})

# --- Run App ---
if __name__ == "__main__":
    app.run(port=5000, debug=True)
