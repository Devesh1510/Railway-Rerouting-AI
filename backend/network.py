# network.py

# =========================================================
# INDIAN RAILWAY NETWORK MODEL
# =========================================================
#
# This file represents the railway network as a graph.
#
# Stations = Nodes
# Railway sections = Edges
#
# Designed for:
#
# - Dynamic routing
# - Section blocking
# - Automatic rerouting
# - Congestion management
# - Train simulation
# - Rescheduling
# - AI decision making
#
# =========================================================


# =========================================================
# RAILWAY NETWORK
# =========================================================

RAILWAY_NETWORK = {

    # =====================================================
    # SOLAPUR → DAUND → URULI → HADAPSAR → PUNE
    # =====================================================

    "Solapur": {

        "Daund": {
            "distance_km": 75,
            "travel_time": 70,
            "capacity": 2
        }

    },


    "Daund": {

        "Solapur": {
            "distance_km": 75,
            "travel_time": 70,
            "capacity": 2
        },

        "Uruli": {
            "distance_km": 55,
            "travel_time": 50,
            "capacity": 2
        },

        # ---------------------------------------------
        # DIVERSION TOWARDS DDCC
        # ---------------------------------------------

        "DDCC": {
            "distance_km": 35,
            "travel_time": 35,
            "capacity": 2
        }

    },


    "Uruli": {

        "Daund": {
            "distance_km": 55,
            "travel_time": 50,
            "capacity": 2
        },

        "Hadapsar": {
            "distance_km": 30,
            "travel_time": 25,
            "capacity": 2
        }

    },


    "Hadapsar": {

        "Uruli": {
            "distance_km": 30,
            "travel_time": 25,
            "capacity": 2
        },

        "Pune": {
            "distance_km": 10,
            "travel_time": 12,
            "capacity": 3
        }

    },


    # =====================================================
    # PUNE ↔ GHORPURI
    #
    # IMPORTANT:
    #
    # Ghorpuri belongs to the Miraj / Satara side.
    #
    # It is NOT connected to Daund in this model.
    # =====================================================

    "Pune": {

        "Hadapsar": {
            "distance_km": 10,
            "travel_time": 12,
            "capacity": 3
        },

        "Ghorpuri": {
            "distance_km": 5,
            "travel_time": 7,
            "capacity": 3
        }

    },


    "Ghorpuri": {

        "Pune": {
            "distance_km": 5,
            "travel_time": 7,
            "capacity": 3
        },

        "Satara": {
            "distance_km": 110,
            "travel_time": 120,
            "capacity": 2
        }

    },


    # =====================================================
    # MIRAJ → SATARA → PUNE
    # =====================================================

    "Miraj": {

        "Satara": {
            "distance_km": 150,
            "travel_time": 165,
            "capacity": 2
        }

    },


    "Satara": {

        "Miraj": {
            "distance_km": 150,
            "travel_time": 165,
            "capacity": 2
        },

        "Ghorpuri": {
            "distance_km": 110,
            "travel_time": 120,
            "capacity": 2
        }

    },


    # =====================================================
    # DAUND → DDCC → AHILYANAGAR
    # =====================================================

    "DDCC": {

        "Daund": {
            "distance_km": 35,
            "travel_time": 35,
            "capacity": 2
        },

        "Ahilyanagar": {
            "distance_km": 120,
            "travel_time": 120,
            "capacity": 2
        }

    },


    "Ahilyanagar": {

        "DDCC": {
            "distance_km": 120,
            "travel_time": 120,
            "capacity": 2
        },

        "Manmad": {
            "distance_km": 150,
            "travel_time": 150,
            "capacity": 2
        }

    },


    # =====================================================
    # AHILYANAGAR → MANMAD → KALYAN
    # =====================================================

    "Manmad": {

        "Ahilyanagar": {
            "distance_km": 150,
            "travel_time": 150,
            "capacity": 3
        },

        "Kalyan": {
            "distance_km": 180,
            "travel_time": 180,
            "capacity": 3
        }

    },


    "Kalyan": {

        "Manmad": {
            "distance_km": 180,
            "travel_time": 180,
            "capacity": 3
        },

        "Pune": {
            "distance_km": 120,
            "travel_time": 130,
            "capacity": 2
        }

    }

}


# =========================================================
# SECTION STATUS
# =========================================================

SECTION_STATUS = {}


# =========================================================
# SECTION KEY
# =========================================================

def section_key(station_a, station_b):

    """
    Creates a consistent ID for a railway section.

    Example:

        section_key("Uruli", "Hadapsar")

    and

        section_key("Hadapsar", "Uruli")

    produce the same ID.
    """

    return tuple(
        sorted(
            [station_a, station_b]
        )
    )


# =========================================================
# INITIALIZE SECTIONS
# =========================================================

def initialize_sections():

    """
    Creates an initial status for every
    railway section.
    """

    SECTION_STATUS.clear()

    for station, connections in RAILWAY_NETWORK.items():

        for destination in connections:

            key = section_key(
                station,
                destination
            )

            if key not in SECTION_STATUS:

                SECTION_STATUS[key] = {
                    "status": "OPEN",
                    "reason": None
                }


# =========================================================
# SET SECTION STATUS
# =========================================================

def set_section_status(
    station_a,
    station_b,
    status,
    reason=None
):

    """
    Change the status of a railway section.

    status can be:

        OPEN
        BLOCKED
        RESTRICTED
    """

    key = section_key(
        station_a,
        station_b
    )

    if key not in SECTION_STATUS:

        raise ValueError(
            f"Railway section "
            f"{station_a} - {station_b} "
            f"does not exist"
        )

    SECTION_STATUS[key]["status"] = status

    SECTION_STATUS[key]["reason"] = reason


# =========================================================
# GET SECTION STATUS
# =========================================================

def get_section_status(
    station_a,
    station_b
):

    """
    Returns the current status
    of a railway section.
    """

    key = section_key(
        station_a,
        station_b
    )

    return SECTION_STATUS.get(
        key,
        {
            "status": "UNKNOWN",
            "reason": None
        }
    )


# =========================================================
# CHECK SECTION AVAILABILITY
# =========================================================

def is_section_available(
    station_a,
    station_b
):

    """
    Returns True if a train can
    currently use the section.
    """

    status = get_section_status(
        station_a,
        station_b
    )

    return (
        status["status"] != "BLOCKED"
    )


# =========================================================
# GET NEIGHBOURS
# =========================================================

def get_neighbors(station):

    """
    Returns all stations directly
    connected to a station.
    """

    return RAILWAY_NETWORK.get(
        station,
        {}
    )


# =========================================================
# GET SECTION
# =========================================================

def get_section(
    station_a,
    station_b
):

    """
    Returns railway section information.
    """

    return RAILWAY_NETWORK.get(
        station_a,
        {}
    ).get(
        station_b
    )


# =========================================================
# INITIALIZE NETWORK
# =========================================================

initialize_sections()