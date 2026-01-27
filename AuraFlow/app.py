from flask import Flask, render_template, jsonify, request
import math
import time

app = Flask(__name__)

# ========== ROUTE WAYPOINTS ==========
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

# Hospital location
HOSPITAL_LAT = 13.0380
HOSPITAL_LNG = 80.2100
ARRIVAL_THRESHOLD = 0.15  # km - distance to consider "arrived"

# ========== SIMULATION STATE ==========
simulation_state = {
    "ambulance": {
        "id": "AMB-001",
        "lat": 13.0827,
        "lng": 80.2707,
        "speed": 45,
        "status": "waiting",
        "destination": "City Hospital",
        "current_waypoint_index": 0
    },
    "junctions": [
        {"id": "J1", "name": "Anna Nagar Signal", "lat": 13.0850, "lng": 80.2650, "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 65},
        {"id": "J2", "name": "Koyambedu Junction", "lat": 13.0700, "lng": 80.2300, "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 80},
        {"id": "J3", "name": "Vadapalani Signal", "lat": 13.0500, "lng": 80.2120, "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 55},
        {"id": "J4", "name": "City Hospital Gate", "lat": 13.0380, "lng": 80.2100, "signal": "normal", "distance": 0, "eta": 0, "traffic_density": 40},
    ],
    "police_alerts": [],
    "geofence_radius": 5,
    "route_blocked": False,
    "reroute_active": False,
    "simulation_running": False,
    "golden_hour_remaining": 60,
    "distance_to_hospital": 0,
    "eta_hospital": 0,
    "total_distance": 0,
    "distance_covered": 0
}

# ========== HAVERSINE FORMULA ==========
def haversine(lat1, lng1, lat2, lng2):
    R = 6371
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)
    
    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

# ========== CHECK IF ARRIVED ==========
def check_arrival():
    amb = simulation_state["ambulance"]
    distance_to_hospital = haversine(amb["lat"], amb["lng"], HOSPITAL_LAT, HOSPITAL_LNG)
    
    if distance_to_hospital <= ARRIVAL_THRESHOLD:
        simulation_state["simulation_running"] = False
        simulation_state["ambulance"]["status"] = "arrived"
        simulation_state["ambulance"]["lat"] = HOSPITAL_LAT
        simulation_state["ambulance"]["lng"] = HOSPITAL_LNG
        return True
    return False

# ========== GEOFENCE CHECK ==========
def check_geofence():
    amb = simulation_state["ambulance"]
    alerts = []
    
    # Calculate distance to hospital
    dist_to_hospital = haversine(amb["lat"], amb["lng"], HOSPITAL_LAT, HOSPITAL_LNG)
    simulation_state["distance_to_hospital"] = round(dist_to_hospital, 2)
    
    if amb["speed"] > 0:
        simulation_state["eta_hospital"] = round((dist_to_hospital / amb["speed"]) * 60, 1)
    else:
        simulation_state["eta_hospital"] = 0
    
    for junction in simulation_state["junctions"]:
        distance = haversine(amb["lat"], amb["lng"], junction["lat"], junction["lng"])
        junction["distance"] = round(distance, 2)
        
        if amb["speed"] > 0:
            junction["eta"] = round((distance / amb["speed"]) * 60, 1)
        else:
            junction["eta"] = 0
        
        # Geofence logic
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
                "timestamp": time.strftime("%H:%M:%S")
            })
        else:
            junction["signal"] = "normal"
    
    simulation_state["police_alerts"] = alerts
    return alerts

# ========== GET CURRENT ROUTE ==========
def get_current_route():
    if simulation_state["reroute_active"]:
        return alternate_route
    return route_waypoints

# ========== ROUTES ==========
@app.route('/')
def home():
    return render_template('admin.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

@app.route('/ambulance')
def ambulance_view():
    return render_template('ambulance.html')

@app.route('/police')
def police_view():
    return render_template('police.html')

# ========== API ENDPOINTS ==========
@app.route('/api/state')
def get_state():
    check_geofence()
    return jsonify(simulation_state)

@app.route('/api/start')
def start_simulation():
    simulation_state["simulation_running"] = True
    simulation_state["ambulance"]["status"] = "moving"
    simulation_state["ambulance"]["current_waypoint_index"] = 0
    simulation_state["golden_hour_remaining"] = 60
    return jsonify({"status": "started"})

@app.route('/api/stop')
def stop_simulation():
    simulation_state["simulation_running"] = False
    simulation_state["ambulance"]["status"] = "stopped"
    return jsonify({"status": "stopped"})

@app.route('/api/move_ambulance')
def move_ambulance():
    # Check if simulation is running
    if not simulation_state["simulation_running"]:
        return jsonify({"status": "not running"})
    
    # Check if already arrived
    if simulation_state["ambulance"]["status"] == "arrived":
        return jsonify({"status": "arrived"})
    
    # Check arrival first
    if check_arrival():
        return jsonify({
            "status": "arrived",
            "message": "Ambulance reached City Hospital!"
        })
    
    route = get_current_route()
    amb = simulation_state["ambulance"]
    current_index = amb["current_waypoint_index"]
    
    # Safety check for waypoint index
    if current_index >= len(route) - 1:
        # Force arrival if at last waypoint
        simulation_state["simulation_running"] = False
        amb["status"] = "arrived"
        amb["lat"] = HOSPITAL_LAT
        amb["lng"] = HOSPITAL_LNG
        return jsonify({"status": "arrived", "message": "Ambulance reached City Hospital!"})
    
    # Get next waypoint
    next_waypoint = route[current_index + 1]
    
    # Calculate direction
    lat_diff = next_waypoint["lat"] - amb["lat"]
    lng_diff = next_waypoint["lng"] - amb["lng"]
    
    # Slower movement factor for smooth animation
    move_factor = 0.06
    
    # Calculate new position
    new_lat = amb["lat"] + (lat_diff * move_factor)
    new_lng = amb["lng"] + (lng_diff * move_factor)
    
    # Check distance to next waypoint
    distance_to_next = haversine(new_lat, new_lng, next_waypoint["lat"], next_waypoint["lng"])
    
    # If close to waypoint, snap to it and move to next
    if distance_to_next < 0.08:
        amb["current_waypoint_index"] = current_index + 1
        new_lat = next_waypoint["lat"]
        new_lng = next_waypoint["lng"]
    
    # Update position
    amb["lat"] = new_lat
    amb["lng"] = new_lng
    
    # Update golden hour (decrease by small amount)
    simulation_state["golden_hour_remaining"] = max(0, simulation_state["golden_hour_remaining"] - 0.03)
    
    # Check arrival again after movement
    check_arrival()
    check_geofence()
    
    return jsonify(simulation_state)

@app.route('/api/trigger_reroute')
def trigger_reroute():
    simulation_state["route_blocked"] = True
    simulation_state["reroute_active"] = True
    
    # Find closest waypoint on alternate route
    amb = simulation_state["ambulance"]
    min_dist = float('inf')
    closest_idx = 0
    
    for i, wp in enumerate(alternate_route):
        dist = haversine(amb["lat"], amb["lng"], wp["lat"], wp["lng"])
        if dist < min_dist:
            min_dist = dist
            closest_idx = i
    
    simulation_state["ambulance"]["current_waypoint_index"] = closest_idx
    
    return jsonify({
        "status": "rerouted",
        "message": "Roadblock detected! A* algorithm activated. New route calculated.",
        "new_route": alternate_route
    })

@app.route('/api/clear_reroute')
def clear_reroute():
    simulation_state["route_blocked"] = False
    simulation_state["reroute_active"] = False
    return jsonify({"status": "route cleared"})

@app.route('/api/reset')
def reset_simulation():
    simulation_state["ambulance"]["lat"] = 13.0827
    simulation_state["ambulance"]["lng"] = 80.2707
    simulation_state["ambulance"]["current_waypoint_index"] = 0
    simulation_state["ambulance"]["status"] = "waiting"
    simulation_state["route_blocked"] = False
    simulation_state["reroute_active"] = False
    simulation_state["simulation_running"] = False
    simulation_state["golden_hour_remaining"] = 60
    simulation_state["distance_covered"] = 0
    simulation_state["distance_to_hospital"] = 0
    simulation_state["eta_hospital"] = 0
    
    for junction in simulation_state["junctions"]:
        junction["signal"] = "normal"
    
    simulation_state["police_alerts"] = []
    
    return jsonify({"status": "reset"})

@app.route('/api/route')
def get_route():
    return jsonify(get_current_route())

@app.route('/api/set_speed', methods=['POST'])
def set_speed():
    data = request.json
    simulation_state["ambulance"]["speed"] = data.get("speed", 45)
    return jsonify({"status": "speed updated", "speed": simulation_state["ambulance"]["speed"]})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)