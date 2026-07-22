"""
Smart Ambulance Routing Simulation - Backend
Simulates an ambulance moving along a route with geofenced traffic-signal
preemption at junctions, police alerting, and dynamic rerouting.
"""

import logging
import math
import os
import threading
import time

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# A lock guards every read-modify-write of simulation_state so concurrent
# requests (e.g. the browser polling /api/state while /api/move_ambulance
# runs) can't interleave and corrupt it.
state_lock = threading.Lock()

# ========== ROUTE DATA ==========
route_waypoints = [
    {"lat": 13.0827, "lng": 80.2707, "name": "Start Point"},
    {"lat": 13.0815, "lng": 80.2685, "name": "Waypoint 1"},
    {"lat": 13.0800, "lng": 80.2660, "name": "Waypoint 2"},
    {"lat": 13.0850, "lng": 80.2650, "name": "Anna Nagar Signal"},
    {"lat": 13.0820, "lng": 80.2580, "name": "Waypoint 3"},
    {"lat": 13.0780, "lng": 80.2500, "name": "Waypoint 4"},
    {"lat": 13.0750, "lng": 80.2420, "name": "Waypoint 5"},
    {"lat": 13.0700, "lng": 80.2300, "name": "Koyambedu Junction"},
    {"lat": 13.0650, "lng": 80.2250, "name": "Waypoint 6"},
    {"lat": 13.0600, "lng": 80.2200, "name": "Waypoint 7"},
    {"lat": 13.0550, "lng": 80.2160, "name": "Waypoint 8"},
    {"lat": 13.0500, "lng": 80.2120, "name": "Vadapalani Signal"},
    {"lat": 13.0450, "lng": 80.2110, "name": "Waypoint 9"},
    {"lat": 13.0410, "lng": 80.2105, "name": "Waypoint 10"},
    {"lat": 13.0380, "lng": 80.2100, "name": "City Hospital"},
]

alternate_route = [
    {"lat": 13.0827, "lng": 80.2707, "name": "Start Point"},
    {"lat": 13.0850, "lng": 80.2680, "name": "Alt Waypoint 1"},
    {"lat": 13.0880, "lng": 80.2620, "name": "Alt Waypoint 2"},
    {"lat": 13.0900, "lng": 80.2500, "name": "Thirumangalam"},
    {"lat": 13.0870, "lng": 80.2400, "name": "Alt Waypoint 3"},
    {"lat": 13.0820, "lng": 80.2300, "name": "Alt Waypoint 4"},
    {"lat": 13.0750, "lng": 80.2200, "name": "Alt Waypoint 5"},
    {"lat": 13.0650, "lng": 80.2100, "name": "Alt Waypoint 6"},
    {"lat": 13.0600, "lng": 80.2050, "name": "Porur"},
    {"lat": 13.0520, "lng": 80.2080, "name": "Alt Waypoint 7"},
    {"lat": 13.0450, "lng": 80.2095, "name": "Alt Waypoint 8"},
    {"lat": 13.0380, "lng": 80.2100, "name": "City Hospital"},
]

HOSPITAL_LAT = 13.0380
HOSPITAL_LNG = 80.2100
ARRIVAL_THRESHOLD_KM = 0.15
MIN_SPEED_KMH = 5
MAX_SPEED_KMH = 120
TICK_SECONDS = 1.0  # assumed real-world seconds represented by one /api/move_ambulance call


# ========== GEOMETRY HELPERS ==========
def haversine(lat1, lng1, lat2, lng2):
    """Great-circle distance in km between two lat/lng points."""
    R = 6371
    lat1_rad, lat2_rad = math.radians(lat1), math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def route_total_distance(route):
    return sum(haversine(route[i]["lat"], route[i]["lng"], route[i + 1]["lat"], route[i + 1]["lng"])
               for i in range(len(route) - 1))


def route_distance_covered(route, index, current_lat, current_lng):
    """Distance already traveled along `route` up to waypoint `index`, plus
    the partial leg to the ambulance's current position."""
    covered = sum(haversine(route[i]["lat"], route[i]["lng"], route[i + 1]["lat"], route[i + 1]["lng"])
                  for i in range(index))
    if index < len(route):
        covered += haversine(route[index]["lat"], route[index]["lng"], current_lat, current_lng)
    return covered


# ========== SIMULATION STATE ==========
def build_junctions():
    return [
        {"id": "J1", "name": "Anna Nagar Signal", "lat": 13.0850, "lng": 80.2650,
         "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 65},
        {"id": "J2", "name": "Koyambedu Junction", "lat": 13.0700, "lng": 80.2300,
         "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 80},
        {"id": "J3", "name": "Vadapalani Signal", "lat": 13.0500, "lng": 80.2120,
         "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 55},
        {"id": "J4", "name": "City Hospital Gate", "lat": 13.0380, "lng": 80.2100,
         "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 40},
    ]


def initial_state():
    return {
        "ambulance": {
            "id": "AMB-001",
            "lat": 13.0827,
            "lng": 80.2707,
            "speed": 45,
            "status": "waiting",
            "destination": "City Hospital",
            "current_waypoint_index": 0,
        },
        "junctions": build_junctions(),
        "police_alerts": [],
        "geofence_radius": 5,
        "route_blocked": False,
        "reroute_active": False,
        "simulation_running": False,
        "golden_hour_remaining": 60,
        "distance_to_hospital": 0,
        "eta_hospital": 0,
        "total_distance": round(route_total_distance(route_waypoints), 2),
        "distance_covered": 0,
        "progress_percent": 0,
    }


simulation_state = initial_state()


# ========== CORE LOGIC (all callers must hold state_lock) ==========
def get_current_route():
    return alternate_route if simulation_state["reroute_active"] else route_waypoints


def check_arrival():
    amb = simulation_state["ambulance"]
    dist = haversine(amb["lat"], amb["lng"], HOSPITAL_LAT, HOSPITAL_LNG)
    if dist <= ARRIVAL_THRESHOLD_KM:
        simulation_state["simulation_running"] = False
        amb["status"] = "arrived"
        amb["lat"] = HOSPITAL_LAT
        amb["lng"] = HOSPITAL_LNG
        simulation_state["distance_to_hospital"] = 0
        simulation_state["eta_hospital"] = 0
        simulation_state["progress_percent"] = 100
        return True
    return False


def update_progress():
    route = get_current_route()
    amb = simulation_state["ambulance"]
    total = route_total_distance(route)
    covered = route_distance_covered(route, amb["current_waypoint_index"], amb["lat"], amb["lng"])
    simulation_state["total_distance"] = round(total, 2)
    simulation_state["distance_covered"] = round(min(covered, total), 2)
    simulation_state["progress_percent"] = round(min(covered, total) / total * 100, 1) if total > 0 else 0


def check_geofence():
    amb = simulation_state["ambulance"]
    alerts = []

    dist_to_hospital = haversine(amb["lat"], amb["lng"], HOSPITAL_LAT, HOSPITAL_LNG)
    simulation_state["distance_to_hospital"] = round(dist_to_hospital, 2)
    simulation_state["eta_hospital"] = round((dist_to_hospital / amb["speed"]) * 60, 1) if amb["speed"] > 0 else 0

    for junction in simulation_state["junctions"]:
        distance = haversine(amb["lat"], amb["lng"], junction["lat"], junction["lng"])
        junction["distance"] = round(distance, 2)
        junction["eta"] = round((distance / amb["speed"]) * 60, 1) if amb["speed"] > 0 else 0

        if distance <= simulation_state["geofence_radius"]:
            if distance <= 0.5:
                junction["signal"] = "green"
            elif distance <= 1.5:
                junction["signal"] = "preparing"
            elif distance <= 3:
                junction["signal"] = "clearing"
            else:
                junction["signal"] = "alerted"

            if distance <= 1:
                priority = "CRITICAL"
            elif distance <= 2:
                priority = "HIGH"
            else:
                priority = "MEDIUM"

            alerts.append({
                "junction_id": junction["id"],
                "junction_name": junction["name"],
                "distance": junction["distance"],
                "eta": junction["eta"],
                "message": f"Ambulance approaching! ETA: {junction['eta']} min",
                "priority": priority,
                "traffic_density": junction["traffic_density"],
                "action": "CLEAR IMMEDIATELY" if distance <= 1.5 else "PREPARE TO CLEAR",
                "timestamp": time.strftime("%H:%M:%S"),
            })
        else:
            junction["signal"] = "normal"

    simulation_state["police_alerts"] = alerts
    return alerts


def advance_ambulance():
    """Moves the ambulance one tick along the current route, at a pace
    derived from its actual speed rather than a fixed animation fraction."""
    route = get_current_route()
    amb = simulation_state["ambulance"]
    current_index = amb["current_waypoint_index"]

    if current_index >= len(route) - 1:
        simulation_state["simulation_running"] = False
        amb["status"] = "arrived"
        amb["lat"], amb["lng"] = HOSPITAL_LAT, HOSPITAL_LNG
        return

    next_wp = route[current_index + 1]
    leg_distance = haversine(amb["lat"], amb["lng"], next_wp["lat"], next_wp["lng"])

    # km covered this tick, from real speed (km/h) and tick length
    step_km = amb["speed"] * (TICK_SECONDS / 3600)
    move_factor = min(1.0, step_km / leg_distance) if leg_distance > 0 else 1.0

    new_lat = amb["lat"] + (next_wp["lat"] - amb["lat"]) * move_factor
    new_lng = amb["lng"] + (next_wp["lng"] - amb["lng"]) * move_factor

    if haversine(new_lat, new_lng, next_wp["lat"], next_wp["lng"]) < 0.08:
        amb["current_waypoint_index"] = current_index + 1
        new_lat, new_lng = next_wp["lat"], next_wp["lng"]

    amb["lat"], amb["lng"] = new_lat, new_lng

    # Golden hour ticks down in real time, independent of animation speed
    simulation_state["golden_hour_remaining"] = round(
        max(0, simulation_state["golden_hour_remaining"] - TICK_SECONDS / 60), 2
    )


# ========== PAGE ROUTES ==========
@app.route("/")
def home():
    return render_template("admin.html")


@app.route("/admin")
def admin():
    return render_template("admin.html")


@app.route("/ambulance")
def ambulance_view():
    return render_template("ambulance.html")


@app.route("/police")
def police_view():
    return render_template("police.html")


# ========== API ENDPOINTS ==========
@app.route("/api/state")
def get_state():
    with state_lock:
        check_geofence()
        update_progress()
        return jsonify(simulation_state)


@app.route("/api/start")
def start_simulation():
    with state_lock:
        if simulation_state["ambulance"]["status"] == "arrived":
            return jsonify({"status": "error", "message": "Ambulance already arrived. Reset first."}), 400
        simulation_state["simulation_running"] = True
        simulation_state["ambulance"]["status"] = "moving"
        return jsonify({"status": "started"})


@app.route("/api/stop")
def stop_simulation():
    with state_lock:
        simulation_state["simulation_running"] = False
        if simulation_state["ambulance"]["status"] != "arrived":
            simulation_state["ambulance"]["status"] = "stopped"
        return jsonify({"status": "stopped"})


@app.route("/api/move_ambulance")
def move_ambulance():
    with state_lock:
        if not simulation_state["simulation_running"]:
            return jsonify({"status": "not running"})

        if simulation_state["ambulance"]["status"] == "arrived":
            return jsonify({"status": "arrived"})

        advance_ambulance()

        if check_arrival():
            check_geofence()
            update_progress()
            return jsonify({"status": "arrived", "message": "Ambulance reached City Hospital!", **{"state": simulation_state}})

        check_geofence()
        update_progress()
        return jsonify(simulation_state)


@app.route("/api/trigger_reroute")
def trigger_reroute():
    with state_lock:
        if simulation_state["reroute_active"]:
            return jsonify({"status": "already rerouted"})

        simulation_state["route_blocked"] = True
        simulation_state["reroute_active"] = True

        amb = simulation_state["ambulance"]
        closest_idx = min(
            range(len(alternate_route)),
            key=lambda i: haversine(amb["lat"], amb["lng"], alternate_route[i]["lat"], alternate_route[i]["lng"]),
        )
        amb["current_waypoint_index"] = closest_idx

        logger.info("Reroute triggered at waypoint index %d", closest_idx)
        return jsonify({
            "status": "rerouted",
            "message": "Roadblock detected! A* algorithm activated. New route calculated.",
            "new_route": alternate_route,
        })


@app.route("/api/clear_reroute")
def clear_reroute():
    with state_lock:
        simulation_state["route_blocked"] = False
        simulation_state["reroute_active"] = False
        return jsonify({"status": "route cleared"})


@app.route("/api/reset")
def reset_simulation():
    with state_lock:
        global simulation_state
        simulation_state = initial_state()
        return jsonify({"status": "reset"})


@app.route("/api/route")
def get_route():
    with state_lock:
        return jsonify(get_current_route())


@app.route("/api/set_speed", methods=["POST"])
def set_speed():
    data = request.get_json(silent=True)
    if not data or "speed" not in data:
        return jsonify({"status": "error", "message": "JSON body with a 'speed' field is required"}), 400

    try:
        speed = float(data["speed"])
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "'speed' must be a number"}), 400

    if not (MIN_SPEED_KMH <= speed <= MAX_SPEED_KMH):
        return jsonify({
            "status": "error",
            "message": f"'speed' must be between {MIN_SPEED_KMH} and {MAX_SPEED_KMH} km/h",
        }), 400

    with state_lock:
        simulation_state["ambulance"]["speed"] = speed
    return jsonify({"status": "speed updated", "speed": speed})


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


# ========== ERROR HANDLERS ==========
@app.errorhandler(404)
def not_found(_e):
    return jsonify({"status": "error", "message": "Not found"}), 404


@app.errorhandler(500)
def server_error(e):
    logger.exception("Unhandled server error")
    return jsonify({"status": "error", "message": "Internal server error"}), 500


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=debug_mode, host="0.0.0.0", port=port)
