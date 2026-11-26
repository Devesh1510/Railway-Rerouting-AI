# routing.py

# =========================================================
# DYNAMIC RAILWAY ROUTING ENGINE
# =========================================================
#
# Responsibilities:
# 1. Find fastest available route
# 2. Avoid blocked sections
# 3. Find multiple genuinely different routes
# 4. Provide route statistics
# 5. Support temporary incident-based blockages
#
# Foundation for:
# - Dynamic rerouting
# - Section handling
# - Congestion management
# - Train rescheduling
# - AI decision making
# =========================================================

import heapq

from network import (
    RAILWAY_NETWORK,
    get_neighbors,
    is_section_available
)


# =========================================================
# SECTION ID
# =========================================================

def edge_key(a, b):
    """
    Creates a unique ID for a railway section.

    Direction does not matter.

    Uruli -> Hadapsar
    Hadapsar -> Uruli

    Both become the same section.
    """

    return tuple(sorted([a, b]))


# =========================================================
# FIND FASTEST AVAILABLE ROUTE
# =========================================================

def find_route(
    origin,
    destination,
    blocked_sections=None
):
    """
    Find the fastest currently available route.

    Parameters
    ----------
    origin : str
        Starting station.

    destination : str
        Destination station.

    blocked_sections : set
        Additional sections that should temporarily
        be treated as unavailable.

        Example:

        {
            edge_key("Uruli", "Hadapsar")
        }

    Returns
    -------
    dict or None

    {
        "route": [...],
        "travel_time": minutes,
        "distance": km
    }

    Returns None if no route exists.
    """

    if blocked_sections is None:
        blocked_sections = set()

    if origin not in RAILWAY_NETWORK:
        return None

    if destination not in RAILWAY_NETWORK:
        return None

    queue = []

    # (cost, station, route, distance)
    heapq.heappush(
        queue,
        (
            0,
            origin,
            [origin],
            0
        )
    )

    best_time = {}

    while queue:

        total_time, current, route, distance = (
            heapq.heappop(queue)
        )

        # -------------------------------------------------
        # DESTINATION REACHED
        # -------------------------------------------------

        if current == destination:

            return {
                "route": route,
                "travel_time": total_time,
                "distance": distance
            }

        # -------------------------------------------------
        # IGNORE INFERIOR PATH
        # -------------------------------------------------

        if (
            current in best_time
            and best_time[current] <= total_time
        ):
            continue

        best_time[current] = total_time

        # -------------------------------------------------
        # EXPLORE NEIGHBOURS
        # -------------------------------------------------

        for next_station, section in get_neighbors(
            current
        ).items():

            current_section = edge_key(
                current,
                next_station
            )

            # -------------------------------------------------
            # TEMPORARY INCIDENT BLOCK
            # -------------------------------------------------

            if current_section in blocked_sections:
                continue

            # -------------------------------------------------
            # PERMANENT / CURRENT NETWORK BLOCK
            # -------------------------------------------------

            if not is_section_available(
                current,
                next_station
            ):
                continue

            # -------------------------------------------------
            # CALCULATE NEW COST
            # -------------------------------------------------

            new_time = (
                total_time +
                section["travel_time"]
            )

            new_distance = (
                distance +
                section["distance_km"]
            )

            new_route = route + [
                next_station
            ]

            heapq.heappush(
                queue,
                (
                    new_time,
                    next_station,
                    new_route,
                    new_distance
                )
            )

    return None


# =========================================================
# FIND MULTIPLE DIFFERENT ROUTES
# =========================================================

def find_alternative_routes(
    origin,
    destination,
    max_routes=3
):
    """
    Find up to max_routes genuinely different
    available routes.

    The fastest route is found first.

    Individual sections of discovered routes are
    temporarily blocked to discover alternatives.

    Identical routes are never returned.
    """

    first_route = find_route(
        origin,
        destination
    )

    if not first_route:
        return []

    routes = [
        first_route
    ]

    route_signatures = {
        tuple(first_route["route"])
    }

    candidates = []

    discovered_routes = [
        first_route
    ]

    # -----------------------------------------------------
    # DISCOVER ALTERNATIVES
    # -----------------------------------------------------

    route_index = 0

    while (
        route_index < len(discovered_routes)
        and len(routes) < max_routes
    ):

        base_route = discovered_routes[
            route_index
        ]

        route_index += 1

        stations = base_route["route"]

        for i in range(
            len(stations) - 1
        ):

            blocked_section = edge_key(
                stations[i],
                stations[i + 1]
            )

            candidate = find_route_with_blocked_sections(
                origin,
                destination,
                {
                    blocked_section
                }
            )

            if not candidate:
                continue

            signature = tuple(
                candidate["route"]
            )

            # -------------------------------------------------
            # DON'T ADD DUPLICATES
            # -------------------------------------------------

            if signature in route_signatures:
                continue

            route_signatures.add(
                signature
            )

            heapq.heappush(
                candidates,
                (
                    candidate["travel_time"],
                    signature,
                    candidate
                )
            )

        # -----------------------------------------------------
        # TAKE BEST NEW CANDIDATE
        # -----------------------------------------------------

        if candidates:

            _, _, next_candidate = (
                heapq.heappop(candidates)
            )

            discovered_routes.append(
                next_candidate
            )

            signature = tuple(
                next_candidate["route"]
            )

            if signature not in {
                tuple(r["route"])
                for r in routes
            }:

                routes.append(
                    next_candidate
                )

    return routes[:max_routes]


# =========================================================
# ROUTE SEARCH WITH TEMPORARILY BLOCKED SECTIONS
# =========================================================

def find_route_with_blocked_sections(
    origin,
    destination,
    temporarily_blocked
):
    """
    Find a route while additionally treating
    selected sections as blocked.

    This DOES NOT modify the real network.

    It is used for:

    - Incident simulation
    - Alternative route generation
    - What-if analysis
    - Dynamic rerouting
    """

    if temporarily_blocked is None:
        temporarily_blocked = set()

    if origin not in RAILWAY_NETWORK:
        return None

    if destination not in RAILWAY_NETWORK:
        return None

    queue = []

    heapq.heappush(
        queue,
        (
            0,
            origin,
            [origin],
            0
        )
    )

    best_time = {}

    while queue:

        total_time, current, route, distance = (
            heapq.heappop(queue)
        )

        # -------------------------------------------------
        # DESTINATION
        # -------------------------------------------------

        if current == destination:

            return {
                "route": route,
                "travel_time": total_time,
                "distance": distance
            }

        # -------------------------------------------------
        # IGNORE INFERIOR PATH
        # -------------------------------------------------

        if (
            current in best_time
            and best_time[current] <= total_time
        ):
            continue

        best_time[current] = total_time

        # -------------------------------------------------
        # EXPLORE NETWORK
        # -------------------------------------------------

        for next_station, section in get_neighbors(
            current
        ).items():

            section_id = edge_key(
                current,
                next_station
            )

            # -------------------------------------------------
            # TEMPORARY BLOCK
            # -------------------------------------------------

            if section_id in temporarily_blocked:
                continue

            # -------------------------------------------------
            # CURRENT NETWORK BLOCK
            # -------------------------------------------------

            if not is_section_available(
                current,
                next_station
            ):
                continue

            # -------------------------------------------------
            # CALCULATE NEW PATH
            # -------------------------------------------------

            new_time = (
                total_time +
                section["travel_time"]
            )

            new_distance = (
                distance +
                section["distance_km"]
            )

            new_route = route + [
                next_station
            ]

            heapq.heappush(
                queue,
                (
                    new_time,
                    next_station,
                    new_route,
                    new_distance
                )
            )

    return None


# =========================================================
# ROUTE SUMMARY
# =========================================================

def route_summary(route_result):

    if not route_result:

        return {
            "available": False,
            "route": [],
            "travel_time": None,
            "distance": None
        }

    return {
        "available": True,
        "route": route_result["route"],
        "travel_time": route_result["travel_time"],
        "distance": route_result["distance"]
    }


# =========================================================
# FORMAT ROUTE
# =========================================================

def format_route(route_result):

    if not route_result:
        return "NO ROUTE AVAILABLE"

    return " → ".join(
        route_result["route"]
    )