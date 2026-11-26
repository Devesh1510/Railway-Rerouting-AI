# multi_train_simulator.py

from datetime import datetime, timedelta

from routing import find_route
from network import get_section

from section_controller import SectionController


# ============================================================
# TRAIN
# ============================================================

class SimulatedTrain:

    def __init__(
        self,
        train_no,
        name,
        origin,
        destination,
        priority=1
    ):

        self.train_no = train_no
        self.name = name
        self.origin = origin
        self.destination = destination
        self.priority = priority

        # ----------------------------------------------------
        # FIND INITIAL ROUTE
        # ----------------------------------------------------

        route_result = find_route(
            origin,
            destination
        )

        if not route_result:

            raise ValueError(
                f"No route available for "
                f"{origin} -> {destination}"
            )

        self.planned_route = (
            route_result["route"].copy()
        )

        self.current_route = (
            route_result["route"].copy()
        )

        # Index of current station
        self.current_index = 0

        self.current_station = (
            self.current_route[0]
        )

        self.current_section = None

        self.state = "WAITING"

        self.delay_minutes = 0

        self.rerouted = False

        self.reroute_reason = None

        self.total_distance = (
            route_result["distance"]
        )

        self.planned_travel_time = (
            route_result["travel_time"]
        )

        self.remaining_travel_time = (
            route_result["travel_time"]
        )

        self.created_at = datetime.now()

        self.last_update = datetime.now()


    # ========================================================
    # NEXT STATION
    # ========================================================

    def get_next_station(self):

        if (
            self.current_index
            >= len(self.current_route) - 1
        ):

            return None

        return self.current_route[
            self.current_index + 1
        ]


    # ========================================================
    # CURRENT SECTION
    # ========================================================

    def get_current_section(self):

        next_station = (
            self.get_next_station()
        )

        if not next_station:

            return None

        return {

            "from":
                self.current_station,

            "to":
                next_station
        }



        # ========================================================
    # APPLY REROUTE
    # ========================================================

    def apply_reroute(
        self,
        new_route,
        reason=None
    ):

        if not new_route:
            return False

        if self.current_station not in new_route:
            return False

        # ----------------------------------------------------
        # Find current station in the new route
        # ----------------------------------------------------

        try:

            new_index = new_route.index(
                self.current_station
            )

        except ValueError:

            return False

        # ----------------------------------------------------
        # Apply new route
        # ----------------------------------------------------

        self.current_route = list(
            new_route
        )

        self.current_index = (
            new_index
        )

        self.current_section = None

        self.rerouted = True

        self.reroute_reason = (
            reason
            or "AI selected alternative route"
        )

        # ----------------------------------------------------
        # Recalculate remaining travel time
        # ----------------------------------------------------

        remaining_time = 0

        for i in range(
            self.current_index,
            len(self.current_route) - 1
        ):

            section = get_section(

                self.current_route[i],

                self.current_route[i + 1]
            )

            if section:

                remaining_time += (
                    section["travel_time"]
                )

        self.remaining_travel_time = (
            remaining_time
        )

        return True
    
    # ========================================================
    # STATUS
    # ========================================================

    def status(self):

        return {

            "train_no":
                self.train_no,

            "name":
                self.name,

            "origin":
                self.origin,

            "destination":
                self.destination,

            "priority":
                self.priority,

            "state":
                self.state,

            "current_station":
                self.current_station,

            "current_section":
                self.current_section,

            "planned_route":
                self.planned_route,

            "current_route":
                self.current_route,

            "delay_minutes":
                self.delay_minutes,

            "rerouted":
                self.rerouted,

            "reroute_reason":
                self.reroute_reason,

            "remaining_travel_time":
                self.remaining_travel_time
        }


# ============================================================
# MULTI TRAIN SIMULATOR
# ============================================================

class MultiTrainSimulator:

    def __init__(self):

        self.trains = {}

        self.simulation_time = (
            datetime.now()
        )

        # ----------------------------------------------------
        # TIME-AWARE SECTION CONTROLLER
        # ----------------------------------------------------

        self.section_controller = (
            SectionController(self)
        )


    # ========================================================
    # ADD TRAIN
    # ========================================================

    def add_train(
        self,
        train_no,
        name,
        origin,
        destination,
        priority=1
    ):

        train = SimulatedTrain(

            train_no,

            name,

            origin,

            destination,

            priority
        )

        self.trains[
            train_no
        ] = train

        return train


    # ========================================================
    # GET TRAIN
    # ========================================================

    def get_train(
        self,
        train_no
    ):

        return self.trains.get(
            train_no
        )



        # ========================================================
    # EVALUATE REROUTE OPTIONS
    # ========================================================

    def evaluate_reroute(
        self,
        train
    ):

        from routing import (
            find_alternative_routes
        )

        # ----------------------------------------------------
        # Only held trains should normally be evaluated
        # ----------------------------------------------------

        if train.state != "HELD":

            return {

                "decision":
                    "HOLD",

                "train_no":
                    train.train_no,

                "reason":
                    "Train is not currently held.",

                "confidence":
                    100
            }

        current_station = (
            train.current_station
        )

        destination = (
            train.destination
        )

        # ----------------------------------------------------
        # Find alternative routes
        # ----------------------------------------------------

        alternatives = (
            find_alternative_routes(

                current_station,

                destination,

                max_routes=3
            )
        )

        # ----------------------------------------------------
        # No alternatives
        # ----------------------------------------------------

        if not alternatives:

            return {

                "decision":
                    "HOLD",

                "train_no":
                    train.train_no,

                "section":
                    self._format_current_section(
                        train
                    ),

                "reason":
                    "No alternative route is currently available.",

                "confidence":
                    99,

                "alternative_routes":
                    []
            }

        # ----------------------------------------------------
        # Current route travel time
        # ----------------------------------------------------

        current_route_result = {

            "route":
                train.current_route[
                    train.current_index:
                ],

            "travel_time":
                self._calculate_route_time(

                    train.current_route[
                        train.current_index:
                    ]
                )
        }

        current_time = (
            current_route_result[
                "travel_time"
            ]
        )

        # ----------------------------------------------------
        # Remove identical current route
        # ----------------------------------------------------

        genuinely_different = []

        current_signature = tuple(
            train.current_route[
                train.current_index:
            ]
        )

        for route in alternatives:

            candidate_signature = tuple(
                route["route"]
            )

            if candidate_signature == (
                current_signature
            ):
                continue

            genuinely_different.append(
                route
            )

        # ----------------------------------------------------
        # No genuinely different route
        # ----------------------------------------------------

        if not genuinely_different:

            return {

                "decision":
                    "HOLD",

                "train_no":
                    train.train_no,

                "section":
                    self._format_current_section(
                        train
                    ),

                "reason":
                    "No genuinely different alternative route is currently available.",

                "confidence":
                    99,

                "alternative_routes":
                    []
            }

        # ----------------------------------------------------
        # Evaluate alternatives
        # ----------------------------------------------------

        evaluated = []

        for route in genuinely_different:

            route_time = (
                route["travel_time"]
            )

            additional_time = (
                route_time -
                current_time
            )

            evaluated.append({

                "route":
                    route["route"],

                "travel_time":
                    route_time,

                "distance":
                    route["distance"],

                "additional_time":
                    additional_time
            })

        # ----------------------------------------------------
        # Select fastest alternative
        # ----------------------------------------------------

        best = min(

            evaluated,

            key=lambda x:
                x["travel_time"]
        )

        # ----------------------------------------------------
        # REROUTE decision
        #
        # Allow an alternative if it is not excessively
        # slower than continuing on the congested route.
        # ----------------------------------------------------

        MAX_EXTRA_TIME = 30

        if (
            best["additional_time"]
            <= MAX_EXTRA_TIME
        ):

            confidence = 95

            if best["additional_time"] <= 0:
                confidence = 99

            elif best["additional_time"] <= 10:
                confidence = 97

            elif best["additional_time"] <= 20:
                confidence = 95

            else:
                confidence = 90

            return {

                "decision":
                    "REROUTE",

                "train_no":
                    train.train_no,

                "section":
                    self._format_current_section(
                        train
                    ),

                "current_route":
                    train.current_route[
                        train.current_index:
                    ],

                "selected_route":
                    best["route"],

                "current_travel_time":
                    current_time,

                "alternative_travel_time":
                    best["travel_time"],

                "additional_time":
                    best["additional_time"],

                "distance":
                    best["distance"],

                "alternative_routes":
                    evaluated,

                "reason":
                    "Alternative route provides a better traffic decision than continuing to wait.",

                "confidence":
                    confidence
            }

        # ----------------------------------------------------
        # Alternative is too expensive
        # ----------------------------------------------------

        return {

            "decision":
                "HOLD",

            "train_no":
                train.train_no,

            "section":
                self._format_current_section(
                    train
                ),

            "current_travel_time":
                current_time,

            "alternative_routes":
                evaluated,

            "reason":
                "Alternative routes exist but would introduce excessive additional travel time.",

            "confidence":
                90
        }



        # ========================================================
    # CALCULATE ROUTE TIME
    # ========================================================

    def _calculate_route_time(
        self,
        route
    ):

        total_time = 0

        for i in range(
            len(route) - 1
        ):

            section = get_section(

                route[i],

                route[i + 1]
            )

            if section:

                total_time += (
                    section["travel_time"]
                )

        return total_time


    # ========================================================
    # FORMAT CURRENT SECTION
    # ========================================================

    def _format_current_section(
        self,
        train
    ):

        section = (
            train.get_current_section()
        )

        if not section:

            return None

        return (
            f'{section["from"]} → '
            f'{section["to"]}'
        )

    
    # ========================================================
    # CHECK SECTION OCCUPANCY
    # ========================================================

    def get_section_occupants(
        self,
        station_a,
        station_b
    ):

        reservations = (
            self.section_controller
            .get_occupancy(
                station_a,
                station_b
            )
        )

        return [
            reservation["train_no"]
            for reservation in reservations
        ]


    # ========================================================
    # COMPLETE ACTIVE SECTION
    # ========================================================

    def _complete_active_section(self, train):

        if not train.current_section:
            return False

        section_controller = self.section_controller

        station_a = train.current_section["from"]
        station_b = train.current_section["to"]

        # Find this train's reservation
        reservations = section_controller.get_occupancy(
            station_a,
            station_b
        )

        reservation = next(
            (
                r for r in reservations
                if r["train_no"] == train.train_no
            ),
            None
        )

        if reservation is None:
            return False

        # Train is still travelling
        if self.simulation_time < reservation["exit_time"]:
            return False

        # Section journey is complete — advance train to next station
        next_station = train.current_section["to"]

        train.current_station = next_station

        train.current_index += 1

        train.current_section = None

        section = get_section(
            reservation["from"],
            reservation["to"]
        )

        travel_time = section["travel_time"] if section else 0

        train.remaining_travel_time = max(
            0,
            train.remaining_travel_time - travel_time
        )

        train.state = "WAITING"

        train.last_update = self.simulation_time

        return True

        # ========================================================
    # MOVE ONE TRAIN
    # ========================================================

    def move_train(
        self,
        train
    ):

        # ----------------------------------------------------
        # COMPLETED TRAIN
        # ----------------------------------------------------

        if train.state == "COMPLETED":

            return {

                "train_no":
                    train.train_no,

                "moved":
                    False,

                "state":
                    "COMPLETED",

                "current_station":
                    train.current_station,

                "current_section":
                    None,

                "reason":
                    "TRAIN_COMPLETED",

                "occupied_by":
                    [],

                "delay_minutes":
                    train.delay_minutes
            }

                # ----------------------------------------------------
        # TRAIN CURRENTLY INSIDE A RESERVED SECTION
        # ----------------------------------------------------

        if (
            train.state == "RUNNING"
            and train.current_section is not None
        ):

            section = train.current_section

            reservation_list = (
                self.section_controller
                .get_occupancy(
                    section["from"],
                    section["to"]
                )
            )

            matching_reservation = None

            for reservation in reservation_list:

                if (
                    reservation["train_no"]
                    == train.train_no
                ):

                    matching_reservation = (
                        reservation
                    )

                    break

            if matching_reservation:

                remaining_seconds = (

                    matching_reservation[
                        "exit_time"
                    ]
                    -
                    self.simulation_time
                ).total_seconds()

                remaining_minutes = max(

                    0,

                    int(
                        remaining_seconds
                    )
                )

                if remaining_minutes > 0:

                    return {

                        "train_no":
                            train.train_no,

                        "moved":
                            False,

                        "state":
                            "RUNNING",

                        "current_station":
                            train.current_station,

                        "current_section":
                            train.current_section,

                        "reason":
                            "IN_SECTION",

                        "occupied_by":
                            [],

                        "remaining_section_minutes":
                            remaining_minutes,

                        "delay_minutes":
                            train.delay_minutes
                    }

                
        # ----------------------------------------------------
        # TRAIN CURRENTLY INSIDE A SECTION
        # ----------------------------------------------------

        if (
            train.state == "RUNNING"
            and train.current_section is not None
        ):

            completed = (
                self._complete_active_section(
                    train
                )
            )

            if not completed:

                # Train is still travelling.
                reservation = next(
                    (
                        r
                        for r in
                        self.section_controller.get_occupancy(
                            train.current_section["from"],
                            train.current_section["to"]
                        )
                        if r["train_no"] == train.train_no
                    ),
                    None
                )

                remaining = 0

                if reservation:

                    remaining_seconds = (
                        reservation["exit_time"]
                        - self.simulation_time
                    ).total_seconds()

                    remaining = max(
                        0,
                        int(
                            (remaining_seconds + 59)
                            // 60
                        )
                    )

                return {

                    "train_no":
                        train.train_no,

                    "moved":
                        False,

                    "state":
                        "RUNNING",

                    "current_station":
                        train.current_station,

                    "current_section":
                        train.current_section,

                    "reason":
                        "IN_SECTION",

                    "occupied_by":
                        [],

                    "remaining_section_minutes":
                        remaining,

                    "delay_minutes":
                        train.delay_minutes
                }


        # ----------------------------------------------------
        # DESTINATION REACHED
        # ----------------------------------------------------

        next_station = (
            train.get_next_station()
        )

        if next_station is None:

            train.state = "COMPLETED"

            train.current_section = None

            train.remaining_travel_time = 0

            return {

                "train_no":
                    train.train_no,

                "moved":
                    False,

                "state":
                    "COMPLETED",

                "current_station":
                    train.current_station,

                "current_section":
                    None,

                "reason":
                    None,

                "occupied_by":
                    [],

                "delay_minutes":
                    train.delay_minutes
            }


        current_station = (
            train.current_station
        )


        # ----------------------------------------------------
        # TIME-AWARE CAPACITY CHECK
        # ----------------------------------------------------

        section_controller = (
            self.section_controller
        )

        can_enter = (
            section_controller.can_enter(
                current_station,
                next_station
            )
        )


        # ----------------------------------------------------
        # SECTION FULL
        # ----------------------------------------------------

        if not can_enter:

            occupants = (
                section_controller
                .get_occupancy(
                    current_station,
                    next_station
                )
            )

            occupied_by = [

                reservation[
                    "train_no"
                ]

                for reservation in occupants
            ]


            wait_minutes = (
                section_controller
                .required_wait(
                    current_station,
                    next_station
                )
            )


            train.state = "HELD"

            train.current_section = {

                "from":
                    current_station,

                "to":
                    next_station
            }

            # One simulation step represents
            # one minute of holding.

            train.delay_minutes += 1


            return {

                "train_no":
                    train.train_no,

                "moved":
                    False,

                "state":
                    "HELD",

                "current_station":
                    train.current_station,

                "current_section":
                    train.current_section,

                "reason":
                    "SECTION_CAPACITY",

                "occupied_by":
                    occupied_by,

                "estimated_wait_minutes":
                    wait_minutes,

                "delay_minutes":
                    train.delay_minutes
            }


        # ----------------------------------------------------
        # RESERVE SECTION
        # ----------------------------------------------------

        reservation = (
            section_controller
            .reserve_section(

                train.train_no,

                current_station,

                next_station
            )
        )


        if not reservation["success"]:

            train.state = "HELD"

            train.current_section = {

                "from":
                    current_station,

                "to":
                    next_station
            }

            train.delay_minutes += 1

            return {

                "train_no":
                    train.train_no,

                "moved":
                    False,

                "state":
                    "HELD",

                "current_station":
                    train.current_station,

                "current_section":
                    train.current_section,

                "reason":
                    reservation.get(
                        "reason"
                    ),

                "occupied_by":
                    reservation.get(
                        "occupied_by",
                        []
                    ),

                "delay_minutes":
                    train.delay_minutes
            }


        # ----------------------------------------------------
        # MOVE TRAIN
        # ----------------------------------------------------

        train.current_section = {

            "from":
                current_station,

            "to":
                next_station
        }


        section = get_section(
            current_station,
            next_station
        )


        if section:

            travel_time = (
                section["travel_time"]
            )

        else:

            travel_time = 0


        train.current_station = (
            next_station
        )

        train.current_index += 1


        train.remaining_travel_time = max(

            0,

            train.remaining_travel_time
            - travel_time
        )


        train.state = "RUNNING"

        train.last_update = (
            self.simulation_time
        )


        return {

            "train_no":
                train.train_no,

            "moved":
                True,

            "state":
                "RUNNING",

            "current_station":
                train.current_station,

            "current_section":
                train.current_section,

            "reason":
                None,

            "occupied_by":
                [],

            "delay_minutes":
                train.delay_minutes,

            "section_entry_time":
                reservation[
                    "entry_time"
                ],

            "section_exit_time":
                reservation[
                    "exit_time"
                ],

            "section_travel_time":
                reservation[
                    "travel_time"
                ]
        }


    # ========================================================
    # MOVE ALL TRAINS
    # ========================================================

    def move_all_trains(self):

        # ----------------------------------------------------
        # IMPORTANT:
        #
        # Higher priority trains are processed first.
        #
        # This allows the controller to naturally give
        # preference to higher priority traffic.
        # ----------------------------------------------------

        ordered_trains = sorted(

            self.trains.values(),

            key=lambda train:
                train.priority,

            reverse=True
        )


        results = []


        for train in ordered_trains:

            result = self.move_train(
                train
            )

            results.append(
                result
            )


        return results


    # ========================================================
    # ADVANCE SIMULATION TIME
    # ========================================================

    def advance_time(
        self,
        minutes
    ):

        self.simulation_time += (
            timedelta(
                minutes=minutes
            )
        )

        # Remove expired section
        # reservations.

        self.section_controller.cleanup()

        return self.simulation_time


    # ========================================================
    # GET ALL TRAIN STATUS
    # ========================================================

    def get_all_status(self):

        return [

            train.status()

            for train
            in self.trains.values()
        ]


    # ========================================================
    # SECTION CONFLICTS
    # ========================================================

    def find_section_conflicts(self):

        conflicts = []


        # Use reservations instead of
        # merely looking at train positions.

        network_status = (
            self.section_controller
            .network_status()
        )


        for section in network_status:

            if section["occupied"] <= 1:

                continue


            conflicts.append({

                "section":
                    section["section"],

                "trains":
                    section["occupied_by"],

                "count":
                    section["occupied"],

                "capacity":
                    section["capacity"],

                "available_capacity":
                    section[
                        "available_capacity"
                    ],

                "wait_minutes":
                    section[
                        "wait_minutes"
                    ]
            })


        return conflicts


    # ========================================================
    # SECTION STATUS
    # ========================================================

    def get_section_status(
        self,
        station_a,
        station_b
    ):

        return (
            self.section_controller
            .section_status(
                station_a,
                station_b
            )
        )


    # ========================================================
    # COMPLETE NETWORK STATUS
    # ========================================================

    def get_network_status(self):

        return {

            "simulation_time":
                self.simulation_time,

            "trains":
                self.get_all_status(),

            "sections":
                self.section_controller
                .network_status(),

            "conflicts":
                self.find_section_conflicts()
        }
    

        # ========================================================
    # APPLY REROUTE DECISION
    # ========================================================

    def apply_reroute_decision(
        self,
        decision
    ):

        train_no = (
            decision.get(
                "train_no"
            )
        )

        train = self.get_train(
            train_no
        )

        if train is None:

            return {

                "success":
                    False,

                "train_no":
                    train_no,

                "error":
                    "TRAIN_NOT_FOUND"
            }

        action = (
            decision.get(
                "decision",
                "HOLD"
            )
        )

        # ----------------------------------------------------
        # HOLD
        # ----------------------------------------------------

        if action == "HOLD":

            train.state = "HELD"

            return {

                "success":
                    True,

                "train_no":
                    train_no,

                "action":
                    "HOLD",

                "message":
                    f"Train {train_no} remains held."
            }

        # ----------------------------------------------------
        # REROUTE
        # ----------------------------------------------------

        if action == "REROUTE":

            new_route = (
                decision.get(
                    "selected_route"
                )
            )

            if not new_route:

                return {

                    "success":
                        False,

                    "train_no":
                        train_no,

                    "action":
                        "REROUTE",

                    "error":
                        "NO_SELECTED_ROUTE"
                }

            success = (
                train.apply_reroute(

                    new_route,

                    decision.get(
                        "reason"
                    )
                )
            )

            if not success:

                return {

                    "success":
                        False,

                    "train_no":
                        train_no,

                    "action":
                        "REROUTE",

                    "error":
                        "REROUTE_APPLICATION_FAILED"
                }

            # ------------------------------------------------
            # Train is now ready to continue
            # ------------------------------------------------

            train.state = "WAITING"

            return {

                "success":
                    True,

                "train_no":
                    train_no,

                "action":
                    "REROUTE",

                "message":
                    f"Train {train_no} rerouted successfully.",

                "new_route":
                    train.current_route,

                "rerouted":
                    train.rerouted,

                "reason":
                    train.reroute_reason
            }

        # ----------------------------------------------------
        # UNKNOWN ACTION
        # ----------------------------------------------------

        return {

            "success":
                False,

            "train_no":
                train_no,

            "error":
                "UNKNOWN_DECISION",

            "decision":
                action
        }


        # ========================================================
    # AI REROUTE CYCLE
    # ========================================================

    def run_reroute_cycle(self):

        decisions = []

        # ----------------------------------------------------
        # Process higher priority trains first
        # ----------------------------------------------------

        held_trains = [

            train

            for train
            in self.trains.values()

            if train.state == "HELD"
        ]

        held_trains.sort(

            key=lambda train:
                train.priority,

            reverse=True
        )

        for train in held_trains:

            decision = (
                self.evaluate_reroute(
                    train
                )
            )

            decisions.append(
                decision
            )

        return {

            "status":
                "DECISIONS_REQUIRED",

            "held_train_count":
                len(held_trains),

            "decisions":
                decisions
        }