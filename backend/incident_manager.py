# incident_manager.py

# ============================================================
# DYNAMIC INCIDENT MANAGEMENT ENGINE
# ============================================================
#
# Responsibilities:
#
# 1. Create railway incidents
# 2. Detect trains affected by an incident
# 3. Calculate a new route from the train's CURRENT position
# 4. Respect blocked railway sections
# 5. Calculate additional travel time / delay
# 6. Update train state automatically
#
# ============================================================

from routing import (
    find_route,
    find_route_with_blocked_sections
)

from network import (
    set_section_status,
    get_section_status
)


# ============================================================
# INCIDENT STORE
# ============================================================

INCIDENTS = {}


# ============================================================
# INCIDENT ID GENERATOR
# ============================================================

_incident_counter = 0


def generate_incident_id():
    global _incident_counter

    _incident_counter += 1

    return f"INC-{_incident_counter:03d}"


# ============================================================
# CREATE INCIDENT
# ============================================================

def create_incident(
    incident_type,
    from_station,
    to_station,
    severity="MEDIUM",
    reason=None
):
    """
    Creates and activates a railway incident.

    Example:

    create_incident(
        "TRACK_BLOCKAGE",
        "Uruli",
        "Hadapsar",
        "CRITICAL"
    )
    """

    incident_id = generate_incident_id()

    incident = {
        "incident_id": incident_id,
        "incident_type": incident_type,
        "from_station": from_station,
        "to_station": to_station,
        "severity": severity,
        "reason": reason,
        "active": True
    }

    INCIDENTS[incident_id] = incident

    # --------------------------------------------------------
    # TRACK BLOCKAGE
    # --------------------------------------------------------

    if incident_type == "TRACK_BLOCKAGE":

        set_section_status(
            from_station,
            to_station,
            "BLOCKED",
            reason or "Track blockage"
        )

    # --------------------------------------------------------
    # RESTRICTED SECTION
    # --------------------------------------------------------

    elif incident_type == "TRACK_RESTRICTION":

        set_section_status(
            from_station,
            to_station,
            "RESTRICTED",
            reason or "Track restriction"
        )

    return incident


# ============================================================
# GET INCIDENT
# ============================================================

def get_incident(incident_id):

    return INCIDENTS.get(incident_id)


# ============================================================
# CHECK WHETHER TRAIN IS AFFECTED
# ============================================================

def is_train_affected(train, incident):
    """
    Determines whether the incident affects the train's
    CURRENT or PLANNED route.

    IMPORTANT:
    We check the train's route rather than simply checking
    origin/destination.
    """

    if not incident:
        return False

    if not incident.get("active", False):
        return False

    blocked_from = incident["from_station"]
    blocked_to = incident["to_station"]

    section = (
        blocked_from,
        blocked_to
    )

    reverse_section = (
        blocked_to,
        blocked_from
    )

    # --------------------------------------------------------
    # Check current route
    # --------------------------------------------------------

    current_route = getattr(
        train,
        "current_route",
        []
    )

    for i in range(len(current_route) - 1):

        a = current_route[i]
        b = current_route[i + 1]

        if (
            (a, b) == section
            or
            (a, b) == reverse_section
        ):
            return True

    # --------------------------------------------------------
    # Check planned route
    # --------------------------------------------------------

    planned_route = getattr(
        train,
        "planned_route",
        []
    )

    for i in range(len(planned_route) - 1):

        a = planned_route[i]
        b = planned_route[i + 1]

        if (
            (a, b) == section
            or
            (a, b) == reverse_section
        ):
            return True

    return False


# ============================================================
# FIND CURRENT POSITION
# ============================================================

def get_train_current_station(train):
    """
    Returns the train's current station.

    The simulator already maintains current_station.

    Fallback:
    If current_station is unavailable, use origin.
    """

    current_station = getattr(
        train,
        "current_station",
        None
    )

    if current_station:
        return current_station

    return getattr(
        train,
        "origin",
        None
    )


# ============================================================
# AUTOMATIC REROUTING
# ============================================================

def reroute_train(train, incident):
    """
    Automatically reroutes an affected train.

    CRITICAL RULE:

    The new route MUST begin from the train's
    CURRENT LOCATION.

    Example:

    Train:

        Solapur
            ↓
        Daund   <-- CURRENT LOCATION
            ↓
        Uruli
            ↓
        Hadapsar
            ↓
        Pune

    Incident:

        Uruli → Hadapsar BLOCKED

    New route:

        Daund
          ↓
        DDCC
          ↓
        Ahilyanagar
          ↓
        Manmad
          ↓
        Kalyan
          ↓
        Pune
    """

    if not train:
        return {
            "success": False,
            "reason": "Train object is missing"
        }

    if not incident:
        return {
            "success": False,
            "reason": "Incident is missing"
        }

    if not incident.get("active", False):
        return {
            "success": False,
            "reason": "Incident is not active"
        }

    # --------------------------------------------------------
    # Check whether train is actually affected
    # --------------------------------------------------------

    if not is_train_affected(
        train,
        incident
    ):

        return {
            "success": False,
            "train_no": train.train_no,
            "reason": "Train is not affected by this incident"
        }

    # --------------------------------------------------------
    # CURRENT POSITION
    # --------------------------------------------------------

    current_station = get_train_current_station(
        train
    )

    if not current_station:

        return {
            "success": False,
            "train_no": train.train_no,
            "reason": "Current train position unavailable"
        }

    destination = train.destination

    # --------------------------------------------------------
    # OLD ROUTE
    # --------------------------------------------------------

    old_route = list(
        getattr(
            train,
            "current_route",
            []
        )
    )

    # --------------------------------------------------------
    # BLOCKED SECTION
    # --------------------------------------------------------

    blocked_section = (
        tuple(
            sorted(
                [
                    incident["from_station"],
                    incident["to_station"]
                ]
            )
        )
    )

    # --------------------------------------------------------
    # FIND NEW ROUTE
    #
    # THIS IS THE IMPORTANT FIX.
    #
    # We DO NOT call:
    #
    #     find_route(origin, destination)
    #
    # because that ignores the temporary incident.
    #
    # We call:
    #
    #     find_route_with_blocked_sections()
    #
    # using the CURRENT station.
    # --------------------------------------------------------

    new_route = find_route_with_blocked_sections(
        current_station,
        destination,
        {blocked_section}
    )

    # --------------------------------------------------------
    # NO ALTERNATIVE ROUTE
    # --------------------------------------------------------

    if not new_route:

        train.state = "HELD"

        train.rerouted = False

        train.reroute_reason = (
            f"{incident['incident_type']}: "
            f"No alternate route available"
        )

        return {
            "success": False,
            "train_no": train.train_no,
            "current_station": current_station,
            "reason": "NO_ALTERNATIVE_ROUTE",
            "old_route": old_route,
            "new_route": None
        }

    # --------------------------------------------------------
    # CALCULATE ADDITIONAL DELAY
    # --------------------------------------------------------

    old_remaining = find_route(
        current_station,
        destination
    )

    old_remaining_time = None

    if old_remaining:

        old_remaining_time = old_remaining[
            "travel_time"
        ]

    new_travel_time = new_route[
        "travel_time"
    ]

    if old_remaining_time is not None:

        additional_delay = (
            new_travel_time -
            old_remaining_time
        )

        if additional_delay < 0:
            additional_delay = 0

    else:

        additional_delay = new_travel_time

    # --------------------------------------------------------
    # UPDATE TRAIN
    # --------------------------------------------------------

    train.current_route = list(
        new_route["route"]
    )

    train.rerouted = True

    train.reroute_reason = (
        f"{incident['incident_type']}: "
        f"{incident['from_station']} → "
        f"{incident['to_station']}"
    )

    # Preserve existing delay and add rerouting delay
    train.delay_minutes += additional_delay

    # --------------------------------------------------------
    # TRAIN STATE
    # --------------------------------------------------------

    train.state = "REROUTED"

    # --------------------------------------------------------
    # RESULT
    # --------------------------------------------------------

    return {
        "success": True,
        "train_no": train.train_no,

        "incident": incident,

        "current_station": current_station,

        "old_route": old_route,

        "new_route": new_route["route"],

        "new_travel_time": new_travel_time,

        "new_distance": new_route["distance"],

        "previous_remaining_time": old_remaining_time,

        "additional_delay": additional_delay,

        "total_delay": train.delay_minutes,

        "rerouted": True
    }


# ============================================================
# AUTOMATIC INCIDENT HANDLER
# ============================================================

def handle_incident(train, incident):
    """
    Main entry point for the AI incident system.
    """

    if not incident:
        return {
            "success": False,
            "reason": "Incident not found"
        }

    if not incident.get("active", False):
        return {
            "success": False,
            "reason": "Incident is inactive"
        }

    affected = is_train_affected(
        train,
        incident
    )

    if not affected:

        return {
            "success": True,
            "affected": False,
            "train_no": train.train_no,
            "action": "NO_ACTION"
        }

    result = reroute_train(
        train,
        incident
    )

    result["affected"] = True

    return result


# ============================================================
# RESOLVE INCIDENT
# ============================================================

def resolve_incident(incident_id):

    incident = INCIDENTS.get(
        incident_id
    )

    if not incident:
        return {
            "success": False,
            "reason": "Incident not found"
        }

    set_section_status(
        incident["from_station"],
        incident["to_station"],
        "OPEN",
        None
    )

    incident["active"] = False

    return {
        "success": True,
        "incident": incident
    }


# ============================================================
# LIST ACTIVE INCIDENTS
# ============================================================

def get_active_incidents():

    return [
        incident
        for incident in INCIDENTS.values()
        if incident.get("active", False)
    ]