# main.py
# ============================================================
# AI RAILWAY NETWORK SIMULATOR - FASTAPI SERVER
# ============================================================

import asyncio
import json
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from network import RAILWAY_NETWORK, initialize_sections
from routing import find_route, find_alternative_routes
from multi_train_simulator import MultiTrainSimulator
from decision_engine import DecisionEngine
from traffic_controller import TrafficController
from incident_manager import (
    create_incident,
    resolve_incident,
    get_active_incidents,
    get_incident,
    INCIDENTS
)


# ============================================================
# APP
# ============================================================

app = FastAPI(
    title="AI Railway Network Simulator",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# SIMULATION STATE
# (singleton — shared across all requests)
# ============================================================

simulator = MultiTrainSimulator()
decision_engine = DecisionEngine(simulator)
controller = TrafficController(
    simulator,
    simulator.section_controller,
    decision_engine
)

# ============================================================
# SEED DEFAULT TRAINS
# ============================================================

def seed_trains():
    """Add the default set of trains to the simulation."""
    default_trains = [
        {
            "train_no": "12115",
            "name": "Siddheshwar Express",
            "origin": "Solapur",
            "destination": "Pune",
            "priority": 3
        },
        {
            "train_no": "11020",
            "name": "Konark Express",
            "origin": "Daund",
            "destination": "Pune",
            "priority": 2
        },
        {
            "train_no": "12163",
            "name": "Chennai Express",
            "origin": "Solapur",
            "destination": "Kalyan",
            "priority": 2
        },
        {
            "train_no": "22106",
            "name": "Indrayani Express",
            "origin": "Daund",
            "destination": "Pune",
            "priority": 1
        },
    ]

    for t in default_trains:
        try:
            simulator.add_train(
                t["train_no"],
                t["name"],
                t["origin"],
                t["destination"],
                t["priority"]
            )
        except Exception:
            pass  # train already added or no route


seed_trains()


# ============================================================
# WEBSOCKET MANAGER
# ============================================================

class ConnectionManager:

    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, data: dict):
        message = json.dumps(data, default=str)
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


# ============================================================
# BACKGROUND SIMULATION LOOP
# ============================================================

simulation_running = False


async def simulation_loop():
    """
    Advances the simulation every 3 seconds and
    broadcasts the updated network state to all
    connected WebSocket clients.
    """
    global simulation_running
    simulation_running = True

    while simulation_running:
        await asyncio.sleep(3)

        try:
            # Move trains
            controller.step()

            # Advance clock by 1 simulated minute
            controller.advance_time(1)

            # Broadcast to all clients
            state = _build_state()
            await manager.broadcast({
                "type": "STATE_UPDATE",
                "data": state
            })

        except Exception as exc:
            await manager.broadcast({
                "type": "ERROR",
                "message": str(exc)
            })


@app.on_event("startup")
async def startup():
    asyncio.create_task(simulation_loop())


# ============================================================
# HELPERS
# ============================================================

def _serialise(obj):
    """Make datetime objects JSON-safe."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)


def _build_state() -> dict:
    """Build the full network state payload."""
    trains = []
    for train in simulator.trains.values():
        s = train.status()
        # Normalise state for the frontend
        raw_state = s.get("state", "WAITING")
        if raw_state in ("WAITING", "RUNNING"):
            display_status = "ON TIME"
        elif raw_state == "HELD":
            display_status = "DELAYED"
        elif raw_state in ("REROUTED",):
            display_status = "REROUTED"
        elif raw_state == "COMPLETED":
            display_status = "ARRIVED"
        else:
            display_status = raw_state

        trains.append({
            "id": s["train_no"],
            "name": s["name"],
            "origin": s["origin"],
            "destination": s["destination"],
            "position": s["current_station"],
            "status": display_status,
            "state": raw_state,
            "delay_minutes": s["delay_minutes"],
            "rerouted": s["rerouted"],
            "reroute_reason": s["reroute_reason"],
            "current_route": s["current_route"],
            "planned_route": s["planned_route"],
            "current_section": s["current_section"],
            "remaining_travel_time": s["remaining_travel_time"],
        })

    # Sections
    sections = []
    for section_id, info in _get_all_sections().items():
        sections.append(info)

    # Active incidents
    incidents = [
        {
            "incident_id": inc["incident_id"],
            "type": inc["incident_type"],
            "from": inc["from_station"],
            "to": inc["to_station"],
            "severity": inc["severity"],
            "active": inc["active"],
        }
        for inc in get_active_incidents()
    ]

    return {
        "simulation_time": simulator.simulation_time.isoformat(),
        "trains": trains,
        "sections": sections,
        "incidents": incidents,
        "conflicts": simulator.find_section_conflicts(),
    }


def _get_all_sections() -> dict:
    """Return status for every section in the network."""
    from network import SECTION_STATUS, section_key

    result = {}
    for station, neighbours in RAILWAY_NETWORK.items():
        for dest, data in neighbours.items():
            key = section_key(station, dest)
            if key in result:
                continue
            net_info = SECTION_STATUS.get(key, {"status": "OPEN"})
            result[key] = {
                "id": f"{key[0]}-{key[1]}",
                "from": key[0],
                "to": key[1],
                "status": net_info.get("status", "OPEN"),
                "distance_km": data.get("distance_km"),
                "travel_time": data.get("travel_time"),
                "capacity": data.get("capacity"),
            }
    return result


# ============================================================
# REQUEST MODELS
# ============================================================

class IncidentRequest(BaseModel):
    incident_type: str = "TRACK_BLOCKAGE"
    from_station: str
    to_station: str
    severity: str = "HIGH"
    reason: Optional[str] = None


class AddTrainRequest(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    priority: int = 1


# ============================================================
# REST ENDPOINTS
# ============================================================

# ------------------------------------------------------------
# ROOT
# ------------------------------------------------------------

@app.get("/")
def root():
    return {
        "system": "AI Railway Network Simulator",
        "version": "2.0.0",
        "status": "running",
    }


# ------------------------------------------------------------
# NETWORK TOPOLOGY
# ------------------------------------------------------------

@app.get("/api/network")
def get_network():
    """Return full network topology (stations + sections)."""
    stations = []
    seen = set()
    for station in RAILWAY_NETWORK:
        if station not in seen:
            stations.append({"id": station, "name": station})
            seen.add(station)

    sections = list(_get_all_sections().values())

    return {
        "stations": stations,
        "sections": sections,
    }


# ------------------------------------------------------------
# PATH FINDING
# ------------------------------------------------------------

@app.get("/api/path/{source}/{destination}")
def find_path(source: str, destination: str):
    """Find the fastest route between two stations."""
    if source not in RAILWAY_NETWORK:
        raise HTTPException(404, f"Unknown station: {source}")
    if destination not in RAILWAY_NETWORK:
        raise HTTPException(404, f"Unknown station: {destination}")

    result = find_route(source, destination)
    if not result:
        raise HTTPException(404, "No route available")

    return {
        "source": source,
        "destination": destination,
        "path": result["route"],
        "travel_time_min": result["travel_time"],
        "distance_km": result["distance"],
    }


@app.get("/api/path/{source}/{destination}/alternatives")
def find_alternatives(source: str, destination: str):
    """Find up to 3 alternative routes."""
    routes = find_alternative_routes(source, destination, max_routes=3)
    return {"routes": routes}


# ------------------------------------------------------------
# TRAINS
# ------------------------------------------------------------

@app.get("/api/trains")
def get_trains():
    """Return all trains with current state."""
    state = _build_state()
    return {"trains": state["trains"]}


@app.post("/api/trains")
def add_train(req: AddTrainRequest):
    """Add a new train to the simulation."""
    if req.train_no in simulator.trains:
        raise HTTPException(400, f"Train {req.train_no} already exists")

    try:
        train = simulator.add_train(
            req.train_no,
            req.name,
            req.origin,
            req.destination,
            req.priority
        )
        return {"success": True, "train": train.status()}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/trains/{train_no}")
def get_train(train_no: str):
    """Return a single train's status."""
    train = simulator.get_train(train_no)
    if not train:
        raise HTTPException(404, f"Train {train_no} not found")
    return train.status()


# ------------------------------------------------------------
# SIMULATION CONTROL
# ------------------------------------------------------------

@app.post("/api/simulate/step")
async def simulation_step():
    """
    Manually advance the simulation by one step.
    Moves all trains and advances clock by 1 minute.
    """
    results = controller.step()
    controller.advance_time(1)
    state = _build_state()

    await manager.broadcast({
        "type": "STATE_UPDATE",
        "data": state
    })

    return {
        "success": True,
        "movement_results": results,
        "state": state,
    }


@app.post("/api/simulate/reset")
async def reset_simulation():
    """Reset the simulation to initial state."""
    global simulator, decision_engine, controller

    # Reinitialise network
    initialize_sections()

    # Clear all incidents
    INCIDENTS.clear()

    # Rebuild simulator
    simulator = MultiTrainSimulator()
    decision_engine = DecisionEngine(simulator)
    controller = TrafficController(
        simulator,
        simulator.section_controller,
        decision_engine
    )
    seed_trains()

    state = _build_state()
    await manager.broadcast({
        "type": "RESET",
        "data": state
    })

    return {"success": True, "state": state}


# ------------------------------------------------------------
# AI DECISIONS
# ------------------------------------------------------------

@app.get("/api/decisions")
def get_decisions():
    """Run the AI decision engine and return recommendations."""
    analysis = controller.analyze_traffic()
    return analysis


@app.post("/api/decisions/apply")
async def apply_decisions():
    """Run the AI and apply its decisions immediately."""
    analysis = controller.analyze_traffic()

    if analysis.get("status") == "NO_ACTION_REQUIRED":
        return {
            "status": "NO_ACTION_REQUIRED",
            "message": "No trains currently held.",
            "applied": []
        }

    applied = controller.apply_decisions(
        analysis.get("decisions", [])
    )

    state = _build_state()
    await manager.broadcast({
        "type": "STATE_UPDATE",
        "data": state
    })

    return {
        "status": "DECISIONS_APPLIED",
        "analysis": analysis,
        "applied": applied,
    }


# ------------------------------------------------------------
# INCIDENTS
# ------------------------------------------------------------

@app.get("/api/incidents")
def list_incidents():
    """List all active incidents."""
    return {
        "incidents": [
            {
                "incident_id": inc["incident_id"],
                "type": inc["incident_type"],
                "from": inc["from_station"],
                "to": inc["to_station"],
                "severity": inc["severity"],
                "active": inc["active"],
            }
            for inc in get_active_incidents()
        ]
    }


@app.post("/api/incidents")
async def create_new_incident(req: IncidentRequest):
    """Create a new railway incident (blocks/restricts a section)."""
    incident = create_incident(
        incident_type=req.incident_type,
        from_station=req.from_station,
        to_station=req.to_station,
        severity=req.severity,
        reason=req.reason,
    )

    # Immediately run AI to handle affected trains
    analysis = controller.analyze_traffic()
    applied = {}
    if analysis.get("decisions"):
        applied = controller.apply_decisions(
            analysis["decisions"]
        )

    state = _build_state()
    await manager.broadcast({
        "type": "INCIDENT_CREATED",
        "incident": incident,
        "data": state,
    })

    return {
        "success": True,
        "incident": incident,
        "ai_response": analysis,
        "decisions_applied": applied,
    }


@app.delete("/api/incidents/{incident_id}")
async def resolve_incident_endpoint(incident_id: str):
    """Resolve (clear) an active incident."""
    result = resolve_incident(incident_id)

    if not result.get("success"):
        raise HTTPException(404, f"Incident {incident_id} not found")

    state = _build_state()
    await manager.broadcast({
        "type": "INCIDENT_RESOLVED",
        "incident_id": incident_id,
        "data": state,
    })

    return {"success": True, "incident_id": incident_id}


# ------------------------------------------------------------
# NETWORK STATUS
# ------------------------------------------------------------

@app.get("/api/status")
def get_network_status():
    """Full snapshot of the current network state."""
    return _build_state()


@app.get("/api/conflicts")
def get_conflicts():
    """Return any active section conflicts."""
    return {"conflicts": simulator.find_section_conflicts()}


# ============================================================
# WEBSOCKET
# ============================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Real-time WebSocket connection.

    On connect: sends the current full state immediately.
    Then receives updates pushed by the simulation loop.

    Client can also send:
        { "type": "PING" }   → server replies { "type": "PONG" }
    """
    await manager.connect(websocket)
    try:
        # Send current state immediately on connect
        await websocket.send_text(
            json.dumps({
                "type": "STATE_UPDATE",
                "data": _build_state()
            }, default=str)
        )

        while True:
            try:
                msg = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=30
                )
                data = json.loads(msg)
                if data.get("type") == "PING":
                    await websocket.send_text(
                        json.dumps({"type": "PONG"})
                    )
            except asyncio.TimeoutError:
                # Send heartbeat
                await websocket.send_text(
                    json.dumps({"type": "HEARTBEAT"})
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ============================================================
# START SERVER
# ============================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
