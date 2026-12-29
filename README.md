# Smart ambulance routing simulation

Follow one simulated ambulance from three perspectives. The dispatcher controls the trip, the driver sees route progress and the police dashboard ranks junctions that may need traffic clearance.

[Simulation engine](AuraFlow/app.py) · [Dashboard templates](AuraFlow/templates/) · [Portfolio](https://muhil-dev.vercel.app/)

## Run locally

Use Python 3.9+. These commands use a macOS or Linux shell.

```bash
git clone https://github.com/muhil-amuthan/Traffic_master.git
cd Traffic_master/AuraFlow
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open the following views in separate tabs on the same server.

| View | What to try |
| --- | --- |
| [Admin](http://localhost:5000/admin) | Start the trip, set a speed and trigger a roadblock. |
| [Ambulance](http://localhost:5000/ambulance) | Watch the route, estimated arrival time and progress change. |
| [Police](http://localhost:5000/police) | Compare junction distance, alert priority and the signal state. |

Clear the roadblock and reset the trip to repeat the scenario. The default port is `5000`. Set `PORT` to change it. Leave `FLASK_DEBUG` off outside local development.

## How junctions respond

The Flask application uses Haversine distance to compare the ambulance position with each junction. Signal changes and police alerts use different thresholds.

| Distance from junction | Signal | Police priority |
| --- | --- | --- |
| Up to 0.5 km | `green` | Critical |
| Over 0.5 to 1 km | `preparing` | Critical |
| Over 1 to 1.5 km | `preparing` | High |
| Over 1.5 to 2 km | `clearing` | High |
| Over 2 to 3 km | `clearing` | Medium |
| Over 3 to 5 km | `alerted` | Medium |
| Beyond 5 km | `normal` | No alert |

The dashboards poll one shared, in-memory state protected by a lock. Run one server process so all three views see the same trip. Restarting the process resets the simulation.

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

## Scope

Roadblocks switch the ambulance to the nearest point on a predefined alternate route. All positions, signals and alerts belong to the simulation. There is no connection to emergency services, vehicle GPS or traffic-control hardware.

MIT license.
