# train_simulator.py
# ============================================================
# RAILWAY AI - TRAIN SIMULATION ENGINE
# ============================================================
#
# Purpose:
#
# Simulate trains moving through the railway network.
#
# This is NOT yet the AI decision engine.
#
# It provides the foundation for:
#
#   1. Live train movement
#   2. Section occupation
#   3. Train delays
#   4. Incident detection
#   5. Dynamic rerouting
#   6. Conflict detection
#   7. Rescheduling
#   8. AI-based railway traffic management
#
# ============================================================

from datetime import datetime, timedelta
from routing import find_route
from incident import analyze_train


# ============================================================
# TRAIN STATES
# ============================================================

TRAIN_STATES = {

    "SCHEDULED": "SCHEDULED",

    "RUNNING": "RUNNING",

    "WAITING": "WAITING",

    "REROUTED": "REROUTED",

    "DELAYED": "DELAYED",

    "ARRIVED": "ARRIVED"
}


# ============================================================
# TRAIN CLASS
# ============================================================

class SimulatedTrain:

    def __init__(
        self,
        number,
        name,
        origin,
        destination,
        departure_time,
        planned_route=None
    ):

        self.number = number

        self.name = name

        self.origin = origin

        self.destination = destination

        self.departure_time = departure_time

        # ----------------------------------------------------
        # Planned route
        # ----------------------------------------------------

        if planned_route:

            self.planned_route = planned_route

        else:

            result = find_route(
                origin,
                destination
            )

            if result:

                self.planned_route = result[
                    "route"
                ]

            else:

                self.planned_route = []


        # ----------------------------------------------------
        # Current route
        # ----------------------------------------------------

        self.current_route = list(
            self.planned_route
        )


        # ----------------------------------------------------
        # Current position
        # ----------------------------------------------------

        self.current_station_index = 0

        self.current_station = (
            self.planned_route[0]
            if self.planned_route
            else None
        )


        # ----------------------------------------------------
        # Current section
        # ----------------------------------------------------

        self.current_section = None


        # ----------------------------------------------------
        # State
        # ----------------------------------------------------

        self.state = (
            TRAIN_STATES["SCHEDULED"]
        )


        # ----------------------------------------------------
        # Timing
        # ----------------------------------------------------

        self.actual_departure_time = None

        self.arrival_time = None

        self.delay_minutes = 0


        # ----------------------------------------------------
        # Rerouting information
        # ----------------------------------------------------

        self.rerouted = False

        self.reroute_reason = None

        self.previous_route = None


        # ----------------------------------------------------
        # History
        # ----------------------------------------------------

        self.history = []


    # ========================================================
    # RECORD EVENT
    # ========================================================

    def record_event(
        self,
        event,
        details=None
    ):

        self.history.append({

            "time": datetime.now().isoformat(
                timespec="seconds"
            ),

            "event": event,

            "details": details
        })


    # ========================================================
    # START TRAIN
    # ========================================================

    def start(self):

        if self.state != TRAIN_STATES["SCHEDULED"]:

            return

        self.state = TRAIN_STATES["RUNNING"]

        self.actual_departure_time = (
            datetime.now()
        )

        self.record_event(
            "TRAIN_STARTED",
            {
                "station": self.current_station
            }
        )


    # ========================================================
    # MOVE TO NEXT STATION
    # ========================================================

    def move_to_next_station(self):

        # ----------------------------------------------------
        # Already arrived
        # ----------------------------------------------------

        if self.state == TRAIN_STATES["ARRIVED"]:

            return False


        # ----------------------------------------------------
        # No route
        # ----------------------------------------------------

        if not self.current_route:

            self.state = TRAIN_STATES["WAITING"]

            return False


        # ----------------------------------------------------
        # Last station
        # ----------------------------------------------------

        if (
            self.current_station_index
            >= len(self.current_route) - 1
        ):

            self.state = TRAIN_STATES["ARRIVED"]

            self.arrival_time = datetime.now()

            self.record_event(
                "TRAIN_ARRIVED",
                {
                    "station":
                        self.current_station
                }
            )

            return False


        # ----------------------------------------------------
        # Current station
        # ----------------------------------------------------

        current_station = (
            self.current_route[
                self.current_station_index
            ]
        )


        # ----------------------------------------------------
        # Next station
        # ----------------------------------------------------

        next_station = (
            self.current_route[
                self.current_station_index + 1
            ]
        )


        # ----------------------------------------------------
        # Current section
        # ----------------------------------------------------

        self.current_section = {

            "from": current_station,

            "to": next_station
        }


        # ----------------------------------------------------
        # Move
        # ----------------------------------------------------

        self.current_station_index += 1

        self.current_station = next_station


        # ----------------------------------------------------
        # Check destination
        # ----------------------------------------------------

        if (
            self.current_station
            == self.destination
        ):

            self.state = TRAIN_STATES["ARRIVED"]

            self.arrival_time = datetime.now()

            self.record_event(
                "TRAIN_ARRIVED",
                {
                    "station":
                        self.current_station
                }
            )

        else:

            self.state = TRAIN_STATES["RUNNING"]

            self.record_event(
                "TRAIN_MOVED",
                {
                    "from":
                        current_station,

                    "to":
                        next_station
                }
            )

        return True


    # ========================================================
    # APPLY DELAY
    # ========================================================

    def apply_delay(
        self,
        minutes,
        reason
    ):

        if minutes <= 0:

            return

        self.delay_minutes += minutes

        self.state = TRAIN_STATES["DELAYED"]

        self.record_event(
            "TRAIN_DELAYED",
            {
                "delay_minutes":
                    minutes,

                "reason":
                    reason
            }
        )


    # ========================================================
    # REROUTE TRAIN
    # ========================================================

    def reroute(
        self,
        new_route,
        reason
    ):

        if not new_route:

            return False


        # ----------------------------------------------------
        # Save old route
        # ----------------------------------------------------

        self.previous_route = list(
            self.current_route
        )


        # ----------------------------------------------------
        # Replace route
        # ----------------------------------------------------

        self.current_route = list(
            new_route
        )


        # ----------------------------------------------------
        # Find current station in new route
        # ----------------------------------------------------

        if self.current_station in self.current_route:

            self.current_station_index = (
                self.current_route.index(
                    self.current_station
                )
            )

        else:

            # ------------------------------------------------
            # If current station is not present,
            # put train at beginning of route.
            # ------------------------------------------------

            self.current_station_index = 0

            self.current_station = (
                self.current_route[0]
            )


        # ----------------------------------------------------
        # Update status
        # ----------------------------------------------------

        self.rerouted = True

        self.reroute_reason = reason

        self.state = TRAIN_STATES["REROUTED"]


        # ----------------------------------------------------
        # Record
        # ----------------------------------------------------

        self.record_event(
            "TRAIN_REROUTED",
            {

                "reason":
                    reason,

                "old_route":
                    self.previous_route,

                "new_route":
                    self.current_route
            }
        )

        return True


    # ========================================================
    # GET STATUS
    # ========================================================

    def get_status(self):

        return {

            "train_no":
                self.number,

            "name":
                self.name,

            "origin":
                self.origin,

            "destination":
                self.destination,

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
                self.reroute_reason
        }


# ============================================================
# SIMULATION ENGINE
# ============================================================

class RailwaySimulation:

    def __init__(self):

        self.trains = {}

        self.simulation_time = datetime.now()

        self.events = []


    # ========================================================
    # ADD TRAIN
    # ========================================================

    def add_train(
        self,
        train
    ):

        self.trains[
            train.number
        ] = train


        self.events.append({

            "event":
                "TRAIN_ADDED",

            "train":
                train.number
        })


    # ========================================================
    # GET TRAIN
    # ========================================================

    def get_train(
        self,
        train_number
    ):

        return self.trains.get(
            train_number
        )


    # ========================================================
    # START TRAIN
    # ========================================================

    def start_train(
        self,
        train_number
    ):

        train = self.get_train(
            train_number
        )

        if not train:

            return False

        train.start()

        return True


    # ========================================================
    # MOVE TRAIN
    # ========================================================

    def move_train(
        self,
        train_number
    ):

        train = self.get_train(
            train_number
        )

        if not train:

            return False

        return train.move_to_next_station()


    # ========================================================
    # ANALYZE TRAIN FOR INCIDENT
    # ========================================================

    def analyze_train(
        self,
        train_number
    ):

        train = self.get_train(
            train_number
        )

        if not train:

            return None


        train_data = {

            "number":
                train.number,

            "origin":
                train.origin,

            "destination":
                train.destination,

            "planned_route":
                train.planned_route,

            "current_station":
                train.current_station,

            "status":
                train.state
        }


        return analyze_train(
            train_data
        )


    # ========================================================
    # AUTOMATIC REROUTING
    # ========================================================

    def auto_reroute_train(
        self,
        train_number
    ):

        train = self.get_train(
            train_number
        )

        if not train:

            return None


        analysis = self.analyze_train(
            train_number
        )


        if not analysis:

            return None


        # ----------------------------------------------------
        # No incident
        # ----------------------------------------------------

        if not analysis.get(
            "affected",
            False
        ):

            return {

                "rerouted":
                    False,

                "reason":
                    "TRAIN NOT AFFECTED"
            }


        # ----------------------------------------------------
        # Get alternatives
        # ----------------------------------------------------

        alternatives = analysis.get(
            "alternatives",
            []
        )


        if not alternatives:

            train.state = (
                TRAIN_STATES["WAITING"]
            )

            train.record_event(
                "NO_ALTERNATIVE_ROUTE",
                {
                    "reason":
                        "No alternative route available"
                }
            )

            return {

                "rerouted":
                    False,

                "reason":
                    "NO ALTERNATIVE ROUTE"
            }


        # ----------------------------------------------------
        # Select fastest route
        # ----------------------------------------------------

        best_route = min(

            alternatives,

            key=lambda x:
                x.get(
                    "travel_time",
                    float("inf")
                )
        )


        new_route = best_route[
            "route"
        ]


        # ----------------------------------------------------
        # Reroute
        # ----------------------------------------------------

        train.reroute(

            new_route,

            "AUTOMATIC INCIDENT REROUTING"
        )


        return {

            "rerouted":
                True,

            "train_no":
                train.number,

            "new_route":
                new_route,

            "travel_time":
                best_route.get(
                    "travel_time"
                ),

            "distance":
                best_route.get(
                    "distance"
                )
        }


    # ========================================================
    # AUTO ANALYZE ALL TRAINS
    # ========================================================

    def analyze_all_trains(self):

        results = []

        for train_number in self.trains:

            result = self.analyze_train(
                train_number
            )

            results.append(
                result
            )

        return results


    # ========================================================
    # AUTO REROUTE ALL AFFECTED TRAINS
    # ========================================================

    def auto_reroute_all(self):

        results = []

        for train_number in self.trains:

            result = (
                self.auto_reroute_train(
                    train_number
                )
            )

            if result:

                results.append(
                    result
                )

        return results


    # ========================================================
    # ADVANCE SIMULATION
    # ========================================================

    def advance_time(
        self,
        minutes=1
    ):

        self.simulation_time += timedelta(
            minutes=minutes
        )


        # ----------------------------------------------------
        # Log simulation event
        # ----------------------------------------------------

        self.events.append({

            "event":
                "TIME_ADVANCED",

            "minutes":
                minutes,

            "simulation_time":
                self.simulation_time.isoformat()
        })


    # ========================================================
    # GET COMPLETE SIMULATION STATUS
    # ========================================================

    def get_status(self):

        return {

            "simulation_time":
                self.simulation_time.isoformat(),

            "train_count":
                len(self.trains),

            "trains":
                [
                    train.get_status()

                    for train
                    in self.trains.values()
                ],

            "events":
                self.events
        }


# ============================================================
# DEMO
# ============================================================

if __name__ == "__main__":

    print()
    print("=" * 70)
    print("RAILWAY AI TRAIN SIMULATOR")
    print("=" * 70)


    # --------------------------------------------------------
    # Create simulation
    # --------------------------------------------------------

    simulation = RailwaySimulation()


    # --------------------------------------------------------
    # Create train
    # --------------------------------------------------------

    train = SimulatedTrain(

        number="12169",

        name="PUNE - SOLAPUR SF",

        origin="Solapur",

        destination="Pune",

        departure_time="22:00",

        planned_route=[

            "Solapur",

            "Daund",

            "Uruli",

            "Hadapsar",

            "Pune"
        ]
    )


    # --------------------------------------------------------
    # Add train
    # --------------------------------------------------------

    simulation.add_train(
        train
    )


    # --------------------------------------------------------
    # Start train
    # --------------------------------------------------------

    simulation.start_train(
        "12169"
    )


    print()
    print("INITIAL TRAIN")
    print("-" * 70)

    print(
        simulation
        .get_train("12169")
        .get_status()
    )


    # --------------------------------------------------------
    # Move train
    # --------------------------------------------------------

    print()
    print("MOVING TRAIN")
    print("-" * 70)

    simulation.move_train(
        "12169"
    )

    print(
        simulation
        .get_train("12169")
        .get_status()
    )


    # --------------------------------------------------------
    # Advance simulation
    # --------------------------------------------------------

    simulation.advance_time(
        10
    )


    print()
    print("SIMULATION TIME ADVANCED")
    print("-" * 70)

    print(
        simulation.simulation_time
    )


    print()
    print("=" * 70)
    print("SIMULATION TEST COMPLETE")
    print("=" * 70)