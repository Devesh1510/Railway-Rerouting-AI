# incident.py
# =========================================================
# RAILWAY AI - INCIDENT MANAGEMENT ENGINE
# =========================================================
#
# Responsibilities:
#   - Railway section incidents
#   - Blocked sections
#   - Affected train detection
#   - Planned vs available route comparison
#   - Dynamic rerouting from CURRENT TRAIN LOCATION
#   - Alternative route calculation
#   - Incident clearing
#
# IMPORTANT:
#
# PLANNED ROUTE
#     Original route assigned to the train.
#
# CURRENT ROUTE
#     Remaining route from the train's current position.
#
# AVAILABLE ROUTE
#     Fastest route currently possible after incidents.
#
# =========================================================


from network import (
    set_section_status,
    get_section_status
)

from routing import (
    find_route,
    find_alternative_routes
)


# =========================================================
# ACTIVE INCIDENT STORAGE
# =========================================================

ACTIVE_INCIDENTS = {}


# =========================================================
# SECTION ID
# =========================================================

def section_id(station_a, station_b):
    """
    Creates a consistent railway section identifier.

    Uruli -> Hadapsar
    Hadapsar -> Uruli

    both become:

    Hadapsar-Uruli
    """

    return "-".join(
        sorted(
            [station_a, station_b]
        )
    )


# =========================================================
# CREATE INCIDENT
# =========================================================

def create_incident(
    station_a,
    station_b,
    incident_type="BLOCKED",
    reason="Unknown"
):
    """
    Create a railway section incident.

    Incident type describes WHAT happened.

    Network status describes WHETHER trains can use
    the section.

    Examples:

        TRACK_BLOCKAGE -> BLOCKED
        ACCIDENT       -> BLOCKED
        SIGNAL_FAILURE -> RESTRICTED
        MAINTENANCE    -> RESTRICTED
    """

    incident_key = section_id(
        station_a,
        station_b
    )

    # -----------------------------------------------------
    # Convert incident type into actual network status
    # -----------------------------------------------------

    BLOCKING_INCIDENTS = {
        "BLOCKED",
        "TRACK_BLOCKAGE",
        "ACCIDENT",
        "COLLISION",
        "DERAILMENT",
        "FLOODING",
        "LANDSLIDE"
    }

    RESTRICTED_INCIDENTS = {
        "RESTRICTED",
        "SIGNAL_FAILURE",
        "MAINTENANCE",
        "SPEED_RESTRICTION",
        "CONGESTION"
    }

    if incident_type in BLOCKING_INCIDENTS:
        network_status = "BLOCKED"

    elif incident_type in RESTRICTED_INCIDENTS:
        network_status = "RESTRICTED"

    else:
        network_status = "BLOCKED"

    # -----------------------------------------------------
    # Update actual railway network
    # -----------------------------------------------------

    set_section_status(
        station_a,
        station_b,
        network_status,
        reason
    )

    # -----------------------------------------------------
    # Store incident
    # -----------------------------------------------------

    incident = {
        "id": incident_key,
        "station_a": station_a,
        "station_b": station_b,
        "type": incident_type,
        "network_status": network_status,
        "reason": reason,
        "active": True
    }

    ACTIVE_INCIDENTS[
        incident_key
    ] = incident

    return incident


# =========================================================
# CLEAR INCIDENT
# =========================================================

def clear_incident(
    station_a,
    station_b
):
    """
    Reopen a railway section and deactivate
    the corresponding incident.
    """

    incident_key = section_id(
        station_a,
        station_b
    )

    # -----------------------------------------------------
    # Reopen network section
    # -----------------------------------------------------

    set_section_status(
        station_a,
        station_b,
        "OPEN",
        None
    )

    # -----------------------------------------------------
    # Update incident record
    # -----------------------------------------------------

    if incident_key in ACTIVE_INCIDENTS:

        ACTIVE_INCIDENTS[
            incident_key
        ]["active"] = False

    return {
        "section": incident_key,
        "status": "OPEN"
    }


# =========================================================
# GET ACTIVE INCIDENTS
# =========================================================

def get_active_incidents():

    return [
        incident

        for incident
        in ACTIVE_INCIDENTS.values()

        if incident["active"]
    ]


# =========================================================
# CHECK ROUTE FOR SECTION
# =========================================================

def route_uses_section(
    route,
    station_a,
    station_b
):
    """
    Returns True if the supplied route contains
    the specified railway section.
    """

    if not route:
        return False

    for index in range(
        len(route) - 1
    ):

        current_station = route[index]

        next_station = route[
            index + 1
        ]

        if (
            {
                current_station,
                next_station
            }
            ==
            {
                station_a,
                station_b
            }
        ):

            return True

    return False


# =========================================================
# FIND INCIDENTS AFFECTING PLANNED ROUTE
# =========================================================

def find_route_incidents(
    planned_route
):
    """
    Check whether any active incidents exist
    on the train's planned route.
    """

    affected_incidents = []

    for incident in get_active_incidents():

        if route_uses_section(
            planned_route,
            incident["station_a"],
            incident["station_b"]
        ):

            affected_incidents.append(
                incident
            )

    return affected_incidents


# =========================================================
# FIND PLANNED ROUTE
# =========================================================

def get_planned_route(
    train
):
    """
    Return the train's ORIGINAL route.

    This route does not change after rerouting.
    """

    # -----------------------------------------------------
    # Explicit planned route
    # -----------------------------------------------------

    if train.get("planned_route"):

        return train[
            "planned_route"
        ]

    # -----------------------------------------------------
    # Fallback
    # -----------------------------------------------------

    origin = train.get(
        "origin"
    )

    destination = train.get(
        "destination"
    )

    if not origin or not destination:
        return []

    route = find_route(
        origin,
        destination
    )

    if route:

        return route[
            "route"
        ]

    return []


# =========================================================
# GET CURRENT STATION
# =========================================================

def get_current_station(
    train
):
    """
    Determine where the train currently is.

    Priority:

    1. current_station
    2. last station of current_route
    3. origin
    """

    current_station = train.get(
        "current_station"
    )

    if current_station:
        return current_station

    current_route = train.get(
        "current_route"
    )

    if current_route:
        return current_route[0]

    return train.get(
        "origin"
    )


# =========================================================
# BUILD REMAINING PLANNED ROUTE
# =========================================================

def get_remaining_planned_route(
    train
):
    """
    Extract the portion of the ORIGINAL planned route
    that remains ahead of the train.

    Example:

    Planned:
        Solapur → Daund → Uruli → Hadapsar → Pune

    Current:
        Daund

    Returns:

        Daund → Uruli → Hadapsar → Pune
    """

    planned_route = get_planned_route(
        train
    )

    current_station = get_current_station(
        train
    )

    if not planned_route:
        return []

    if not current_station:
        return planned_route

    if current_station not in planned_route:
        return planned_route

    current_index = planned_route.index(
        current_station
    )

    return planned_route[
        current_index:
    ]


# =========================================================
# FIND AVAILABLE ROUTE
# =========================================================

def get_available_route(
    train
):
    """
    Find the fastest route from the TRAIN'S CURRENT
    LOCATION to its destination.

    This is the critical function for dynamic rerouting.

    We MUST NOT search from the original origin once
    the train is already moving.
    """

    current_station = get_current_station(
        train
    )

    destination = train.get(
        "destination"
    )

    if not current_station or not destination:
        return None

    # Train has already reached destination
    if current_station == destination:

        return {
            "route": [current_station],
            "travel_time": 0,
            "distance": 0
        }

    return find_route(
        current_station,
        destination
    )


# =========================================================
# FIND AVAILABLE ALTERNATIVE ROUTES
# =========================================================

def get_available_alternative_routes(
    train,
    max_routes=3
):
    """
    Find genuinely different routes from the train's
    CURRENT LOCATION to its destination.

    The original planned route is not forced to appear
    if it is blocked.
    """

    current_station = get_current_station(
        train
    )

    destination = train.get(
        "destination"
    )

    if not current_station or not destination:
        return []

    if current_station == destination:
        return []

    routes = find_alternative_routes(
        current_station,
        destination,
        max_routes=max_routes
    )

    return routes


# =========================================================
# ANALYZE ONE TRAIN
# =========================================================

def analyze_train(
    train
):
    """
    Analyze a train against the current railway network.

    Example train:

    {
        "number": "12169",
        "origin": "Solapur",
        "destination": "Pune",

        "planned_route": [
            "Solapur",
            "Daund",
            "Uruli",
            "Hadapsar",
            "Pune"
        ],

        "current_station": "Daund",
        "state": "RUNNING"
    }
    """

    train_number = train.get(
        "number",
        "UNKNOWN"
    )

    origin = train.get(
        "origin"
    )

    destination = train.get(
        "destination"
    )

    current_station = get_current_station(
        train
    )

    # -----------------------------------------------------
    # Validate train
    # -----------------------------------------------------

    if not origin or not destination:

        return {
            "train_no": train_number,
            "affected": False,
            "error":
                "Train must have origin and destination",
            "current_station":
                current_station,
            "planned_route": [],
            "remaining_planned_route": [],
            "available_route": None,
            "alternatives": []
        }

    # -----------------------------------------------------
    # ORIGINAL PLANNED ROUTE
    # -----------------------------------------------------

    planned_route = get_planned_route(
        train
    )

    # -----------------------------------------------------
    # REMAINING PORTION OF ORIGINAL ROUTE
    # -----------------------------------------------------

    remaining_planned_route = (
        get_remaining_planned_route(
            train
        )
    )

    # -----------------------------------------------------
    # INCIDENTS ON ORIGINAL ROUTE
    # -----------------------------------------------------

    affected_incidents = find_route_incidents(
        planned_route
    )

    # -----------------------------------------------------
    # CURRENTLY AVAILABLE ROUTE
    #
    # IMPORTANT:
    # Search from CURRENT STATION.
    # -----------------------------------------------------

    available_route = get_available_route(
        train
    )

    # =====================================================
    # CASE 1
    # =====================================================

    if not affected_incidents:

        return {
            "train_no": train_number,

            "affected": False,

            "reason": None,

            "current_station":
                current_station,

            "planned_route":
                planned_route,

            "remaining_planned_route":
                remaining_planned_route,

            "available_route":
                available_route,

            "alternatives":
                [],

            "incidents":
                []
        }

    # =====================================================
    # CASE 2
    # TRAIN IS AFFECTED
    # =====================================================

    # -----------------------------------------------------
    # Find alternative routes FROM CURRENT LOCATION
    # -----------------------------------------------------

    alternatives = (
        get_available_alternative_routes(
            train,
            max_routes=3
        )
    )

    # -----------------------------------------------------
    # Remove the unchanged remaining route
    # from alternatives.
    # -----------------------------------------------------

    clean_alternatives = []

    for route in alternatives:

        if route is None:
            continue

        route_path = route.get(
            "route",
            []
        )

        if (
            route_path ==
            remaining_planned_route
        ):
            continue

        clean_alternatives.append(
            route
        )

    # -----------------------------------------------------
    # Determine if a route exists
    # -----------------------------------------------------

    if available_route:

        status = "REROUTE_AVAILABLE"

    else:

        status = "NO_ROUTE_AVAILABLE"

    # -----------------------------------------------------
    # Calculate remaining original travel time
    # -----------------------------------------------------

    original_remaining_route_result = (
        find_route_for_exact_path(
            remaining_planned_route
        )
    )

    original_remaining_time = None

    if original_remaining_route_result:

        original_remaining_time = (
            original_remaining_route_result[
                "travel_time"
            ]
        )

    # -----------------------------------------------------
    # Calculate additional delay
    # -----------------------------------------------------

    additional_delay = None

    if (
        available_route
        and original_remaining_time is not None
    ):

        additional_delay = max(
            0,
            available_route["travel_time"]
            - original_remaining_time
        )

    # -----------------------------------------------------
    # Return complete analysis
    # -----------------------------------------------------

    return {

        "train_no":
            train_number,

        "affected":
            True,

        "status":
            status,

        "reason":
            "ACTIVE INCIDENT ON PLANNED ROUTE",

        "current_station":
            current_station,

        "planned_route":
            planned_route,

        "remaining_planned_route":
            remaining_planned_route,

        "available_route":
            available_route,

        "original_remaining_time":
            original_remaining_time,

        "additional_delay":
            additional_delay,

        "alternatives":
            clean_alternatives,

        "incidents":
            affected_incidents
    }


# =========================================================
# FIND TRAVEL TIME FOR AN EXACT PATH
# =========================================================

def find_route_for_exact_path(
    route
):
    """
    Calculate the travel time and distance of a
    specific route path.

    This function intentionally follows the supplied
    path instead of finding a new route.

    It is used to compare:

        ORIGINAL REMAINING TIME

    against:

        REROUTED TIME
    """

    if not route:
        return None

    from network import get_section

    total_time = 0
    total_distance = 0

    for index in range(
        len(route) - 1
    ):

        station_a = route[index]
        station_b = route[index + 1]

        section = get_section(
            station_a,
            station_b
        )

        if not section:
            return None

        total_time += section[
            "travel_time"
        ]

        total_distance += section[
            "distance_km"
        ]

    return {
        "route": route,
        "travel_time": total_time,
        "distance": total_distance
    }


# =========================================================
# ANALYZE MULTIPLE TRAINS
# =========================================================

def analyze_trains(
    trains
):
    """
    Analyze an entire fleet.

    Returns one analysis object per train.
    """

    results = []

    for train in trains:

        result = analyze_train(
            train
        )

        results.append(
            result
        )

    return results


# =========================================================
# GET AFFECTED TRAINS ONLY
# =========================================================

def get_affected_trains(
    trains
):
    """
    Return only trains affected by active incidents.
    """

    analyses = analyze_trains(
        trains
    )

    return [
        result

        for result in analyses

        if result.get(
            "affected",
            False
        )
    ]


# =========================================================
# INCIDENT SUMMARY
# =========================================================

def get_incident_summary():

    active = get_active_incidents()

    return {
        "active_incidents":
            len(active),

        "incidents":
            active
    }