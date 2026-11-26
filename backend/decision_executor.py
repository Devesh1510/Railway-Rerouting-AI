# decision_executor.py

from routing import find_route
from network import get_section


class DecisionExecutor:

    def __init__(self, simulator):
        self.simulator = simulator

    # ========================================================
    # EXECUTE ALL AI DECISIONS
    # ========================================================

    def execute(self, decisions):

        results = []

        for decision in decisions:

            train_no = decision.get("train_no")

            train = self.simulator.get_train(train_no)

            if not train:
                results.append({
                    "success": False,
                    "train_no": train_no,
                    "reason": "TRAIN_NOT_FOUND"
                })
                continue

            decision_type = decision.get("decision")

            # ------------------------------------------------
            # HOLD
            # ------------------------------------------------

            if decision_type == "HOLD":

                result = self.execute_hold(
                    train,
                    decision
                )

                results.append(result)

            # ------------------------------------------------
            # REROUTE
            # ------------------------------------------------

            elif decision_type == "REROUTE":

                result = self.execute_reroute(
                    train,
                    decision
                )

                results.append(result)

            else:

                results.append({
                    "success": False,
                    "train_no": train_no,
                    "reason": "UNKNOWN_DECISION"
                })

        return results


    # ========================================================
    # HOLD TRAIN
    # ========================================================

    def execute_hold(self, train, decision):

        train.state = "HELD"

        train.delay_minutes += 1

        return {
            "success": True,
            "action": "HOLD",
            "train_no": train.train_no,
            "reason": decision.get("reason"),
            "delay_minutes": train.delay_minutes
        }


    # ========================================================
    # REROUTE TRAIN
    # ========================================================

    def execute_reroute(self, train, decision):

        current_station = train.current_station

        destination = train.destination

        old_route = train.current_route.copy()

        # Find route from CURRENT POSITION,
        # not from original origin.

        route_result = find_route(
            current_station,
            destination
        )

        if not route_result:

            train.state = "HELD"

            train.delay_minutes += 1

            return {
                "success": False,
                "action": "HOLD",
                "train_no": train.train_no,
                "reason": "NO_ALTERNATIVE_ROUTE"
            }

        new_route = route_result["route"]

        # -----------------------------------------------
        # Do not reroute to exactly the same route
        # -----------------------------------------------

        if new_route == old_route:

            train.state = "HELD"

            train.delay_minutes += 1

            return {
                "success": False,
                "action": "HOLD",
                "train_no": train.train_no,
                "reason": "NO_DIFFERENT_ROUTE_AVAILABLE"
            }

        # -----------------------------------------------
        # Apply route
        # -----------------------------------------------

        train.current_route = new_route

        train.current_index = 0

        # Current station must be first element

        if new_route[0] != current_station:

            train.current_route = [
                current_station
            ] + new_route

        train.current_index = 0

        train.rerouted = True

        train.reroute_reason = decision.get(
            "reason",
            "AI congestion management"
        )

        # Calculate remaining travel time

        train.remaining_travel_time = (
            route_result["travel_time"]
        )

        # Estimate additional delay

        old_remaining = self.calculate_remaining_time(
            train,
            old_route
        )

        additional_delay = max(
            0,
            route_result["travel_time"] - old_remaining
        )

        train.delay_minutes += additional_delay

        train.state = "RUNNING"

        return {

            "success": True,

            "action": "REROUTE",

            "train_no": train.train_no,

            "old_route": old_route,

            "new_route": new_route,

            "new_travel_time":
                route_result["travel_time"],

            "distance":
                route_result["distance"],

            "additional_delay":
                additional_delay,

            "total_delay":
                train.delay_minutes
        }


    # ========================================================
    # CALCULATE REMAINING TIME ON OLD ROUTE
    # ========================================================

    def calculate_remaining_time(
        self,
        train,
        route
    ):

        if train.current_station not in route:

            return train.remaining_travel_time

        index = route.index(
            train.current_station
        )

        remaining_time = 0

        for i in range(
            index,
            len(route) - 1
        ):

            section = get_section(
                route[i],
                route[i + 1]
            )

            if section:

                remaining_time += section[
                    "travel_time"
                ]

        return remaining_time