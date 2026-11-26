# test_incident.py

from incident import (
    create_incident,
    find_route_incidents,
    get_available_route
)

from network import (
    get_section_status
)


# ============================================================
# INITIAL TRAIN
# ============================================================

train = {
    "number": "12169",
    "name": "PUNE - SOLAPUR SF",

    "origin": "Solapur",
    "destination": "Pune",

    "state": "RUNNING",

    "current_station": "Daund",

    "current_section": {
        "from": "Solapur",
        "to": "Daund"
    },

    "planned_route": [
        "Solapur",
        "Daund",
        "Uruli",
        "Hadapsar",
        "Pune"
    ],

    "current_route": [
        "Solapur",
        "Daund",
        "Uruli",
        "Hadapsar",
        "Pune"
    ],

    "delay_minutes": 0,

    "rerouted": False,

    "reroute_reason": None
}


print("\n==============================")
print("INITIAL TRAIN")
print("==============================")

print(train)


# ============================================================
# CREATE INCIDENT
# ============================================================

incident = create_incident(
    "Uruli",
    "Hadapsar",
    "BLOCKED",
    "Critical track blockage"
)


print("\n==============================")
print("INCIDENT CREATED")
print("==============================")

print(incident)


# ============================================================
# CHECK SECTION STATUS
# ============================================================

print("\n==============================")
print("SECTION STATUS")
print("==============================")

print(
    get_section_status(
        "Uruli",
        "Hadapsar"
    )
)


# ============================================================
# INCIDENT ANALYSIS
# ============================================================

affected_incidents = find_route_incidents(
    train["planned_route"]
)


print("\n==============================")
print("INCIDENT ANALYSIS")
print("==============================")

print("Affected:", bool(affected_incidents))
print("Incidents:", affected_incidents)


# ============================================================
# CURRENT AVAILABLE ROUTE
# ============================================================

available_route = get_available_route(
    train
)


print("\n==============================")
print("AVAILABLE ROUTE")
print("==============================")

print(available_route)


# ============================================================
# EXPECTED REROUTING
# ============================================================

if available_route:

    old_route = train["current_route"]

    new_route = available_route["route"]

    train["current_route"] = new_route

    train["rerouted"] = (
        new_route != old_route
    )

    train["reroute_reason"] = (
        "TRACK_BLOCKAGE: "
        "Uruli → Hadapsar"
    )

    print("\n==============================")
    print("AUTOMATIC REROUTING")
    print("==============================")

    print({
        "success": True,
        "train_no": train["number"],
        "old_route": old_route,
        "new_route": new_route,
        "new_travel_time": available_route["travel_time"],
        "distance": available_route["distance"],
        "rerouted": train["rerouted"]
    })

else:

    print("\n==============================")
    print("NO ALTERNATIVE ROUTE")
    print("==============================")

    train["state"] = "HELD"

    print({
        "success": False,
        "train_no": train["number"],
        "reason": "NO_ROUTE_AVAILABLE"
    })


# ============================================================
# FINAL TRAIN STATE
# ============================================================

print("\n==============================")
print("FINAL TRAIN STATE")
print("==============================")

print(train)