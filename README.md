# 🚑 Smart Ambulance Routing Simulation

## 🔗 Project Links

- **Live Demo:** Not publicly deployed yet. Use the local setup instructions in this README.
- **Source Code:** [GitHub Repository](https://github.com/muhil-amuthan/Traffic_master)
- **Portfolio:** [Muhil Amuthan Portfolio](https://muhil-dev.vercel.app)

## 🔗 Project Links

- **Live Demo:** Not publicly deployed yet. Use the local setup instructions in this README.
- **Source Code:** [GitHub Repository](https://github.com/muhil-amuthan/Traffic_master)
- **Portfolio:** [Muhil Amuthan Portfolio](https://muhil-dev.vercel.app)

> **In one minute:** A Flask-based smart-ambulance traffic simulation with live dashboards, geofenced signal-priority states, route progress and simulated roadblock rerouting.
>
> **Who this is for:** Developers exploring smart-city simulations, geospatial calculations and multi-dashboard web applications.
>
> **Quick start:** Install the Python requirements, run `python app.py`, then open the admin, ambulance or police route.
>
> **Explore:** Start with the features and workflow below, then follow the setup instructions before running the project.


A real-time simulation system that models an ambulance navigating city traffic using **geofenced signal preemption**, **automatic rerouting around roadblocks**, and **live police/dispatch alerts** — built to demonstrate how smart-city IoT could shrink emergency response times.

Three synced dashboards (Admin, Ambulance, Police) all read from a single simulation engine, so every actor sees the same live state.

---

## ✨ Features

- **Live ambulance tracking** — position updates each tick along a real waypoint-based route, computed with the Haversine formula for accurate distance/ETA.
- **Geofenced signal preemption** — as the ambulance nears a junction, its signal state escalates through `normal → alerted → clearing → preparing → green` based on real distance thresholds.
- **Priority-ranked police alerts** — junctions within range generate `CRITICAL / HIGH / MEDIUM` alerts with live ETA and traffic density, so dispatchers know exactly which signal to clear first.
- **Dynamic rerouting** — simulate a roadblock and the ambulance snaps to the nearest point on an alternate route (a stand-in for an A\*-style shortest-path recalculation).
- **Golden hour countdown** — a ticking clock reflecting the critical treatment window, decremented in real time (not animation time).
- **Speed-accurate motion** — ambulance speed (km/h) directly drives how far it moves per tick, keeping ETA and animation consistent.
- **Progress tracking** — live `distance_covered`, `total_distance`, and `progress_percent` for a route progress bar.

---

## 🏗️ Architecture

```
Browser (Admin / Ambulance / Police dashboards)
        │  polls
        ▼
   Flask REST API  ──►  In-memory simulation_state (thread-locked)
        │
        ▼
  Haversine geometry + geofence + rerouting logic
```

The backend is a single Flask app exposing a small REST API. There's no database — the whole simulation lives in one in-memory `simulation_state` object, updated on each poll from the frontend. A `threading.Lock` guards all reads/writes so concurrent requests from multiple dashboards can't corrupt state.

---

## 📂 Project Structure

```
.
├── app.py                 # Flask app: routes, simulation engine, geofence logic
├── templates/
│   ├── admin.html          # Admin/control dashboard
│   ├── ambulance.html      # Driver-facing view
│   └── police.html         # Police/traffic-control view
└── requirements.txt
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.9+

### Installation
```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd <repo-name>
pip install -r requirements.txt
```

### Run
```bash
python app.py
```
The app starts at `http://localhost:5000` by default.

- `/` or `/admin` — Admin dashboard
- `/ambulance` — Ambulance driver view
- `/police` — Police/traffic-control view

### Environment variables
| Variable      | Default | Description                         |
|---------------|---------|--------------------------------------|
| `PORT`        | `5000`  | Port the Flask server listens on     |
| `FLASK_DEBUG` | `0`     | Set to `1` to enable Flask debug mode|

---

## 🔌 API Reference

| Method | Endpoint               | Description                                       |
|--------|-------------------------|---------------------------------------------------|
| GET    | `/api/state`             | Full current simulation state                     |
| GET    | `/api/start`             | Start the simulation                               |
| GET    | `/api/stop`              | Pause the simulation                               |
| GET    | `/api/move_ambulance`    | Advance the ambulance by one tick                  |
| GET    | `/api/trigger_reroute`   | Simulate a roadblock and switch to the alternate route |
| GET    | `/api/clear_reroute`     | Clear the roadblock and return to the primary route |
| GET    | `/api/reset`             | Reset simulation to its initial state              |
| GET    | `/api/route`             | Get the currently active route's waypoints         |
| POST   | `/api/set_speed`         | Set ambulance speed. Body: `{"speed": 45}` (km/h, 5–120) |
| GET    | `/api/health`            | Health check                                       |

**Example — set speed:**
```bash
curl -X POST http://localhost:5000/api/set_speed \
  -H "Content-Type: application/json" \
  -d '{"speed": 60}'
```

---

## 🧠 How the Geofence Logic Works

Each junction has a configurable `geofence_radius` (default 5 km). As the ambulance's Haversine distance to a junction shrinks, its signal state escalates:

| Distance to junction | Signal state | Alert priority |
|-----------------------|---------------|------------------|
| ≤ 0.5 km              | `green`       | CRITICAL          |
| ≤ 1.5 km              | `preparing`   | CRITICAL/HIGH      |
| ≤ 3 km                | `clearing`    | HIGH               |
| ≤ 5 km (geofence)     | `alerted`     | MEDIUM             |
| beyond geofence       | `normal`      | —                  |

This mirrors how a real V2I (vehicle-to-infrastructure) system would progressively hand off control of a traffic signal as an emergency vehicle approaches.

---

## 🛠️ Tech Stack

- **Backend:** Python, Flask
- **Geometry:** Haversine formula for distance/ETA calculations
- **Frontend:** HTML/CSS/JS (polling-based live updates), served via Flask templates

---

## 📌 Notes / Limitations

- This is a **simulation**, not connected to real GPS, traffic-signal hardware, or mapping APIs — waypoints are hand-placed lat/lng coordinates.
- State is in-memory and resets on server restart; not intended for multi-instance/production deployment as-is.
- Rerouting picks the nearest point on a predefined alternate path rather than running a live A\* search — swap in a real routing engine (e.g. OSRM) for production use.

---

## 📄 License

MIT — feel free to use and adapt for academic or personal projects.
