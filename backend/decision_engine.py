# decision_engine.py

from routing import (
    find_route,
    find_route_with_blocked_sections,
    edge_key
)


# ============================================================
# AI DECISION ENGINE
# ============================================================
#
# Decides what should happen when a train is held because of:
#
#   1. SECTION CAPACITY
#   2. TRACK BLOCKAGE
#   3. CONGESTION
#
# Possible decisions:
#
#   HOLD
#   REROUTE
#   NO_ACTION
#
# The engine does NOT blindly reroute.
# It compares the current situation with a genuinely
# different available route.
# ============================================================


class DecisionEngine:

    def __init__(self, simulator):

        self.simulator = simulator


    # ========================================================
    # GET HELD TRAINS
    # ========================================================

    def get_held_trains(self):

        return [
            train
            for train in self.simulator.trains.values()
            if train.state == "HELD"
        ]


    # ========================================================
    # GET TRAIN'S NEXT SECTION
    # ========================================================

    def get_next_section(self, train):

        section = train.get_current_section()

        if not section:
            return None

        return section


    # ========================================================
    # FIND TRAINS OCCUPYING SAME SECTION
    # ========================================================

    def get_occupying_trains(self, train):

        section = self.get_next_section(train)

        if not section:
            return []

        section_id = edge_key(
            section["from"],
            section["to"]
        )

        occupying = []

        for other in self.simulator.trains.values():

            if other.train_no == train.train_no:
                continue

            if other.state == "COMPLETED":
                continue

            other_section = other.get_current_section()

            if not other_section:
                continue

            other_id = edge_key(
                other_section["from"],
                other_section["to"]
            )

            if other_id == section_id:

                occupying.append(other)

        return occupying


    # ========================================================
    # FIND GENUINE ALTERNATIVE ROUTE
    # ========================================================

    def find_alternative_route(self, train):

        section = self.get_next_section(train)

        if not section:
            return None

        blocked_section = edge_key(
            section["from"],
            section["to"]
        )

        route = find_route_with_blocked_sections(
            train.current_station,
            train.destination,
            {blocked_section}
        )

        if not route:
            return None

        # ----------------------------------------------------
        # Make sure it is genuinely different.
        # ----------------------------------------------------

        current_remaining_route = (
            train.current_route[
                train.current_index:
            ]
        )

        if route["route"] == current_remaining_route:

            return None

        return route


    # ========================================================
    # DECIDE FOR ONE TRAIN
    # ========================================================

    def decide_for_train(self, train):

        if train.state != "HELD":

            return {
                "train_no": train.train_no,
                "decision": "NO_ACTION",
                "reason":
                    "Train is not currently held.",
                "confidence": 100
            }


        section = self.get_next_section(train)

        occupying = self.get_occupying_trains(train)

        alternative = self.find_alternative_route(train)


        # ----------------------------------------------------
        # SECTION NAME
        # ----------------------------------------------------

        if section:

            section_name = (
                f"{section['from']} → "
                f"{section['to']}"
            )

        else:

            section_name = "UNKNOWN"


        # ----------------------------------------------------
        # Alternative route information
        # ----------------------------------------------------

        alternative_time = None
        additional_time = None

        if alternative:

            alternative_time = (
                alternative["travel_time"]
            )

            additional_time = (
                alternative_time -
                train.remaining_travel_time
            )


        # ====================================================
        # DECISION 1
        # HIGHER PRIORITY TRAIN
        # ====================================================

        if occupying:

            highest_priority = max(
                other.priority
                for other in occupying
            )

            if train.priority < highest_priority:

                return {
                    "train_no": train.train_no,
                    "decision": "HOLD",
                    "section": section_name,
                    "reason":
                        "Higher-priority train is using "
                        "the congested section.",
                    "confidence": 95,
                    "occupied_by": [
                        other.train_no
                        for other in occupying
                    ],
                    "alternative_route":
                        (
                            alternative["route"]
                            if alternative
                            else None
                        ),
                    "alternative_travel_time":
                        alternative_time,
                    "additional_time":
                        additional_time
                }


        # ====================================================
        # DECISION 2
        # NO ALTERNATIVE
        # ====================================================

        if not alternative:

            return {
                "train_no": train.train_no,
                "decision": "HOLD",
                "section": section_name,
                "reason":
                    "No genuinely different alternative "
                    "route is currently available.",
                "confidence": 99,
                "occupied_by": [
                    other.train_no
                    for other in occupying
                ]
            }


        # ====================================================
        # DECISION 3
        # ALTERNATIVE IS TOO SLOW
        # ====================================================

        if additional_time > 180:

            return {
                "train_no": train.train_no,
                "decision": "HOLD",
                "section": section_name,
                "reason":
                    "Alternative route exists, but the "
                    "additional travel time is excessive. "
                    "Holding is currently more efficient.",
                "confidence": 92,
                "occupied_by": [
                    other.train_no
                    for other in occupying
                ],
                "alternative_route":
                    alternative["route"],
                "alternative_travel_time":
                    alternative_time,
                "additional_time":
                    additional_time
            }


        # ====================================================
        # DECISION 4
        # VIABLE ALTERNATIVE
        # ====================================================

        return {
            "train_no": train.train_no,
            "decision": "REROUTE",
            "section": section_name,
            "reason":
                "A genuinely different alternative route "
                "is available with acceptable additional "
                "travel time.",
            "confidence": 90,
            "occupied_by": [
                other.train_no
                for other in occupying
            ],
            "alternative_route":
                alternative["route"],
            "alternative_travel_time":
                alternative_time,
            "additional_time":
                additional_time
        }


    # ========================================================
    # ANALYSE ENTIRE NETWORK
    # ========================================================

    def analyse_network(self):

        held_trains = self.get_held_trains()

        if not held_trains:

            return {
                "status": "NO_ACTION_REQUIRED",
                "message":
                    "No trains are currently HELD.",
                "decisions": []
            }


        decisions = []

        for train in held_trains:

            decision = self.decide_for_train(train)

            decisions.append(decision)


        return {
            "status": "DECISIONS_REQUIRED",
            "held_train_count":
                len(held_trains),
            "decisions":
                decisions
        }


    # ========================================================
    # APPLY AI DECISION
    # ========================================================

    def apply_decision(self, decision):

        train_no = decision["train_no"]

        train = self.simulator.get_train(
            train_no
        )

        if not train:

            return {
                "success": False,
                "reason":
                    "Train not found."
            }


        action = decision["decision"]


        # ====================================================
        # HOLD
        # ====================================================

        if action == "HOLD":

            train.state = "HELD"

            return {
                "success": True,
                "train_no": train_no,
                "action": "HOLD",
                "message":
                    f"Train {train_no} remains held."
            }


        # ====================================================
        # REROUTE
        # ====================================================

        if action == "REROUTE":

            route = decision.get(
                "alternative_route"
            )

            if not route:

                return {
                    "success": False,
                    "train_no": train_no,
                    "reason":
                        "No alternative route."
                }


            old_route = (
                train.current_route.copy()
            )


            # ------------------------------------------------
            # Important:
            #
            # We are rerouting from the CURRENT station.
            # Do not reset the train to the beginning of
            # its original journey.
            # ------------------------------------------------

            train.current_route = (
                route["route"].copy()
                if isinstance(route, dict)
                else route.copy()
            )


            train.current_index = 0

            train.current_station = (
                train.current_route[0]
            )


            train.rerouted = True

            train.reroute_reason = (
                "AI DECISION ENGINE: "
                "CONGESTION AVOIDANCE"
            )

            train.state = "RUNNING"


            return {
                "success": True,
                "train_no": train_no,
                "action": "REROUTE",
                "old_route": old_route,
                "new_route":
                    train.current_route,
                "message":
                    f"Train {train_no} rerouted "
                    "by AI."
            }


        # ====================================================
        # NO ACTION
        # ====================================================

        return {
            "success": True,
            "train_no": train_no,
            "action": action
        }