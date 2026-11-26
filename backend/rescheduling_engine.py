# rescheduling_engine.py

from routing import find_route_with_blocked_sections, edge_key


# ============================================================
# DYNAMIC RESCHEDULING ENGINE
# ============================================================
#
# Responsibilities:
#
# 1. Examine AI decisions
# 2. Rank trains by operational priority
# 3. Decide which trains should move first
# 4. Prevent multiple trains from being sent onto
#    an already congested alternative route
# 5. Calculate recommended holding time
# 6. Produce an execution plan
#
# This is NOT the final railway AI.
#
# It is the first layer between:
#
#       DECISION ENGINE
#              ↓
#       RESCHEDULING ENGINE
#              ↓
#       TRAIN SIMULATOR
#
# ============================================================


class ReschedulingEngine:

    def __init__(self, simulator, decision_engine):

        self.simulator = simulator
        self.decision_engine = decision_engine

        # Default operational parameters

        self.minimum_hold_minutes = 1

        self.maximum_hold_minutes = 30

        # If an alternative route is only slightly slower,
        # rerouting is attractive.

        self.preferred_extra_time = 60

    # ========================================================
    # GET ACTIVE TRAINS
    # ========================================================

    def get_active_trains(self):

        return [
            train
            for train in self.simulator.trains.values()
            if train.state != "COMPLETED"
        ]

    # ========================================================
    # CALCULATE ROUTE SECTIONS
    # ========================================================

    def get_route_sections(self, route):

        sections = []

        if not route:
            return sections

        for i in range(len(route) - 1):

            sections.append(
                edge_key(
                    route[i],
                    route[i + 1]
                )
            )

        return sections

    # ========================================================
    # COUNT TRAINS ALREADY USING A ROUTE
    # ========================================================

    def count_route_congestion(self, route):

        route_sections = set(
            self.get_route_sections(route)
        )

        if not route_sections:
            return 0

        count = 0

        for train in self.get_active_trains():

            current_section = train.get_current_section()

            if not current_section:
                continue

            section_id = edge_key(
                current_section["from"],
                current_section["to"]
            )

            if section_id in route_sections:

                count += 1

        return count

    # ========================================================
    # CALCULATE RESCHEDULING HOLD
    # ========================================================

    def calculate_hold_time(
        self,
        train,
        occupying_trains
    ):

        if not occupying_trains:
            return 0

        highest_priority = max(
            other.priority
            for other in occupying_trains
        )

        priority_difference = (
            highest_priority - train.priority
        )

        # Higher priority difference means
        # longer recommended holding.

        hold_time = (
            2 +
            max(0, priority_difference) * 2
        )

        hold_time = max(
            self.minimum_hold_minutes,
            hold_time
        )

        hold_time = min(
            self.maximum_hold_minutes,
            hold_time
        )

        return hold_time

    # ========================================================
    # SCORE A RESCHEDULING OPTION
    # ========================================================

    def score_option(
        self,
        train,
        decision,
        congestion
    ):

        score = 100

        # ----------------------------------------------------
        # Delay penalty
        # ----------------------------------------------------

        additional_time = decision.get(
            "additional_time"
        )

        if additional_time is not None:

            score -= min(
                40,
                max(0, additional_time) / 10
            )

        # ----------------------------------------------------
        # Congestion penalty
        # ----------------------------------------------------

        score -= congestion * 10

        # ----------------------------------------------------
        # Priority bonus
        # ----------------------------------------------------

        score += min(
            20,
            train.priority * 3
        )

        # ----------------------------------------------------
        # Keep score within 0-100
        # ----------------------------------------------------

        score = max(
            0,
            min(100, round(score))
        )

        return score

    # ========================================================
    # CREATE PLAN FOR ONE TRAIN
    # ========================================================

    def create_plan_for_train(self, decision):

        train_no = decision["train_no"]

        train = self.simulator.get_train(
            train_no
        )

        if not train:

            return {
                "train_no": train_no,
                "action": "NO_ACTION",
                "reason": "Train not found."
            }

        action = decision.get(
            "decision",
            "NO_ACTION"
        )

        # ====================================================
        # NO ACTION
        # ====================================================

        if action == "NO_ACTION":

            return {
                "train_no": train_no,
                "action": "NO_ACTION",
                "priority": train.priority,
                "score": 100,
                "reason":
                    "No rescheduling action required."
            }

        # ====================================================
        # HOLD
        # ====================================================

        if action == "HOLD":

            occupying = (
                self.decision_engine
                .get_occupying_trains(train)
            )

            hold_time = self.calculate_hold_time(
                train,
                occupying
            )

            score = self.score_option(
                train,
                decision,
                0
            )

            return {

                "train_no": train_no,

                "action": "HOLD",

                "priority": train.priority,

                "hold_minutes": hold_time,

                "score": score,

                "section":
                    decision.get("section"),

                "occupied_by": [
                    other.train_no
                    for other in occupying
                ],

                "reason":
                    decision.get(
                        "reason",
                        "Train should remain held."
                    )
            }

        # ====================================================
        # REROUTE
        # ====================================================

        if action == "REROUTE":

            alternative = decision.get(
                "alternative_route"
            )

            if not alternative:

                return {
                    "train_no": train_no,
                    "action": "HOLD",
                    "priority": train.priority,
                    "hold_minutes":
                        self.minimum_hold_minutes,
                    "score": 0,
                    "reason":
                        "Reroute was recommended but "
                        "no alternative route was supplied."
                }

            congestion = (
                self.count_route_congestion(
                    alternative
                )
            )

            score = self.score_option(
                train,
                decision,
                congestion
            )

            return {

                "train_no": train_no,

                "action": "REROUTE",

                "priority": train.priority,

                "route":
                    alternative,

                "alternative_travel_time":
                    decision.get(
                        "alternative_travel_time"
                    ),

                "additional_time":
                    decision.get(
                        "additional_time"
                    ),

                "congestion":
                    congestion,

                "score":
                    score,

                "reason":
                    decision.get(
                        "reason",
                        "Alternative route selected."
                    )
            }

        # ====================================================
        # UNKNOWN ACTION
        # ====================================================

        return {

            "train_no": train_no,

            "action": "NO_ACTION",

            "priority": train.priority,

            "score": 0,

            "reason":
                f"Unknown decision: {action}"
        }

    # ========================================================
    # BUILD COMPLETE RESCHEDULING PLAN
    # ========================================================

    def build_plan(self, decisions):

        plans = []

        for decision in decisions:

            plan = self.create_plan_for_train(
                decision
            )

            plans.append(plan)

        # ====================================================
        # PRIORITY ORDER
        # ====================================================
        #
        # Higher priority trains are processed first.
        #
        # If priorities are equal, higher score wins.
        #

        plans.sort(
            key=lambda item: (
                item.get("priority", 0),
                item.get("score", 0)
            ),
            reverse=True
        )

        # ====================================================
        # PREVENT ALTERNATIVE ROUTE OVERLOAD
        # ====================================================

        reserved_sections = {}

        final_plans = []

        for plan in plans:

            if plan["action"] != "REROUTE":

                final_plans.append(plan)

                continue

            route = plan.get("route")

            route_sections = (
                self.get_route_sections(route)
            )

            conflict = False

            for section in route_sections:

                if section in reserved_sections:

                    conflict = True

                    break

            if conflict:

                # Instead of sending another train
                # onto the same alternative corridor,
                # hold it temporarily.

                plan["action"] = "HOLD"

                plan["hold_minutes"] = (
                    self.minimum_hold_minutes
                )

                plan["reason"] = (
                    "Alternative route is already "
                    "reserved for a higher-priority "
                    "train. Temporary hold recommended."
                )

                final_plans.append(plan)

                continue

            # Reserve the route for this train

            for section in route_sections:

                reserved_sections[
                    section
                ] = plan["train_no"]

            final_plans.append(plan)

        return {

            "status": "PLAN_CREATED",

            "train_count":
                len(final_plans),

            "plans":
                final_plans,

            "reserved_sections":
                {
                    str(section): train_no
                    for section, train_no
                    in reserved_sections.items()
                }
        }

    # ========================================================
    # ANALYSE + RESCHEDULE
    # ========================================================

    def analyze_and_plan(self):

        result = (
            self.decision_engine
            .analyse_network()
        )

        if result["status"] == (
            "NO_ACTION_REQUIRED"
        ):

            return {

                "status":
                    "NO_ACTION_REQUIRED",

                "message":
                    result["message"],

                "plans": []
            }

        decisions = result.get(
            "decisions",
            []
        )

        return self.build_plan(
            decisions
        )