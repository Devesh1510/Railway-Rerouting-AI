# traffic_controller.py

# ============================================================
# RAILWAY AI - TRAFFIC CONTROLLER
# ============================================================

class TrafficController:
    """
    Central controller for the Railway AI simulation.

    Responsibilities:
        1. Coordinate MultiTrainSimulator
        2. Coordinate SectionController
        3. Move trains
        4. Detect traffic conflicts
        5. Identify HELD trains
        6. Ask DecisionEngine for decisions
        7. Apply AI decisions
        8. Advance simulation time
        9. Provide complete network status
    """

    def __init__(
        self,
        simulator,
        section_controller,
        decision_engine=None
    ):

        self.simulator = simulator
        self.section_controller = section_controller
        self.decision_engine = decision_engine

        self.last_step_results = []
        self.last_decisions = []


    # ============================================================
    # SIMULATION STEP
    # ============================================================

    def step(self):

        results = self.simulator.move_all_trains()

        self.last_step_results = results

        return {
            "simulation_time":
                self.simulator.simulation_time,

            "results":
                results
        }


    # ============================================================
    # ADVANCE SIMULATION TIME
    # ============================================================

    def advance_time(self, minutes):

        if minutes < 0:
            raise ValueError(
                "Simulation time cannot move backwards."
            )

        new_time = self.simulator.advance_time(
            minutes
        )

        # Keep SectionController clock synchronized
        if hasattr(
            self.section_controller,
            "advance_time"
        ):

            self.section_controller.advance_time(
                minutes
            )

        return new_time


    # ============================================================
    # GET HELD TRAINS
    # ============================================================

    def get_held_trains(self):

        return [
            train
            for train in self.simulator.trains.values()
            if train.state == "HELD"
        ]


    # ============================================================
    # ANALYZE TRAFFIC
    # ============================================================

    def analyze_traffic(self):

        held_trains = self.get_held_trains()

        if not held_trains:

            self.last_decisions = []

            return {
                "status":
                    "NO_ACTION_REQUIRED",

                "held_train_count":
                    0,

                "decisions":
                    []
            }


        if self.decision_engine is None:

            return {
                "status":
                    "DECISION_ENGINE_NOT_CONNECTED",

                "held_train_count":
                    len(held_trains),

                "decisions":
                    []
            }


        # Your existing DecisionEngine uses analyse_network()
        if hasattr(
            self.decision_engine,
            "analyse_network"
        ):

            analysis = (
                self.decision_engine
                .analyse_network()
            )

        elif hasattr(
            self.decision_engine,
            "analyze"
        ):

            analysis = (
                self.decision_engine
                .analyze()
            )

        else:

            raise AttributeError(
                "DecisionEngine must provide "
                "analyse_network() or analyze()."
            )


        self.last_decisions = analysis.get(
            "decisions",
            []
        )

        return analysis


    # ============================================================
    # APPLY AI DECISIONS
    # ============================================================

    def apply_decisions(self, decisions=None):

        if decisions is None:
            decisions = self.last_decisions


        if self.decision_engine is None:

            return {
                "status":
                    "DECISION_ENGINE_NOT_CONNECTED",

                "results":
                    []
            }


        results = []


        for decision in decisions:

            if hasattr(
                self.decision_engine,
                "apply_decision"
            ):

                result = (
                    self.decision_engine
                    .apply_decision(
                        decision
                    )
                )

            else:

                result = {
                    "success": False,

                    "train_no":
                        decision.get(
                            "train_no"
                        ),

                    "reason":
                        "DecisionEngine does not "
                        "support apply_decision()."
                }


            results.append(result)


        return {
            "status":
                "DECISIONS_APPLIED",

            "results":
                results
        }


    # ============================================================
    # SECTION STATUS
    # ============================================================

    def get_section_status(self, from_station, to_station):

        return self.section_controller.get_section_status(
        from_station,
        to_station
    )


    # ============================================================
    # ACTIVE NETWORK SECTIONS
    # ============================================================

    def get_active_sections(self):

        sections = {}


        for train in self.simulator.trains.values():

            section = train.get_current_section()

            if not section:
                continue


            key = tuple(
                sorted(
                    [
                        section["from"],
                        section["to"]
                    ]
                )
            )


            if key in sections:
                continue


            try:

                status = (
                    self.section_controller
                    .get_section_status(
                        section["from"],
                        section["to"]
                    )
                )

                sections[key] = status


            except Exception as exc:

                sections[key] = {
                    "section": key,
                    "error": str(exc)
                }


        return list(
            sections.values()
        )


    # ============================================================
    # CONFLICT DETECTION
    # ============================================================

    def get_conflicts(self):

        if hasattr(
            self.simulator,
            "find_section_conflicts"
        ):

            return (
                self.simulator
                .find_section_conflicts()
            )

        return []


    # ============================================================
    # TRAIN STATUS
    # ============================================================

    def get_train_status(self):

        return (
            self.simulator
            .get_all_status()
        )


    # ============================================================
    # COMPLETE NETWORK STATUS
    # ============================================================

    def get_network_status(self):
        trains = []

        for train in self.simulator.trains.values():

            trains.append({
                "train_no": train.train_no,
                "name": train.name,
                "origin": train.origin,
                "destination": train.destination,
                "priority": train.priority,
                "state": train.state,
                "current_station": train.current_station,
                "current_section": train.current_section,
                "planned_route": train.planned_route,
                "current_route": train.current_route,
                "delay_minutes": train.delay_minutes,
                "rerouted": train.rerouted,
                "reroute_reason": train.reroute_reason,
                "remaining_travel_time": train.remaining_travel_time
            })

        held_trains = [
            train
            for train in self.simulator.trains.values()
            if train.state == "HELD"
        ]

        # Use SectionController's own network status API
        try:
            section_status = self.section_controller.network_status()
        except Exception:
            section_status = []

        return {
            "simulation_time": self.section_controller.current_time,
            "train_count": len(trains),
            "held_train_count": len(held_trains),
            "active_sections": section_status,
            "trains": trains
        }

    # ============================================================
    # FULL AI CONTROL CYCLE
    # ============================================================

    def run_control_cycle(
        self,
        advance_minutes=1,
        apply_ai=True
    ):

        # --------------------------------------------------------
        # STEP 1 - MOVE TRAINS
        # --------------------------------------------------------

        movement = self.step()


        # --------------------------------------------------------
        # STEP 2 - ANALYZE TRAFFIC
        # --------------------------------------------------------

        analysis = (
            self.analyze_traffic()
        )


        # --------------------------------------------------------
        # STEP 3 - APPLY AI DECISIONS
        # --------------------------------------------------------

        applied = {
            "status":
                "NOT_APPLIED",

            "results":
                []
        }


        if (
            apply_ai
            and analysis.get("decisions")
        ):

            applied = (
                self.apply_decisions(
                    analysis[
                        "decisions"
                    ]
                )
            )


        # --------------------------------------------------------
        # STEP 4 - ADVANCE CLOCK
        # --------------------------------------------------------

        if advance_minutes > 0:

            self.advance_time(
                advance_minutes
            )


        # --------------------------------------------------------
        # STEP 5 - FINAL NETWORK STATUS
        # --------------------------------------------------------

        return {

            "movement":
                movement,

            "analysis":
                analysis,

            "decisions_applied":
                applied,

            "network":
                self.get_network_status()
        }