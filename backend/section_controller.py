# section_controller.py

from datetime import datetime, timedelta

from network import (
    get_section,
    section_key
)


# ============================================================
# TIME-AWARE SECTION CONTROLLER
# ============================================================

class SectionController:

    def __init__(self, simulator):

        self.simulator = simulator
        self.current_time = datetime.now()

        # Section reservations
        #
        # {
        #     ("Daund", "Solapur"): [
        #         {
        #             "train_no": "12169",
        #             "entry_time": datetime(...),
        #             "exit_time": datetime(...)
        #         }
        #     ]
        # }

        self.reservations = {}


    # ========================================================
    # SECTION CAPACITY
    # ========================================================

    def get_capacity(self, station_a, station_b):

        section = get_section(
            station_a,
            station_b
        )

        if not section:
            return None

        return section.get(
            "capacity",
            1
        )


    # ========================================================
    # TRAVEL TIME
    # ========================================================

    def get_travel_time(
        self,
        station_a,
        station_b
    ):

        section = get_section(
            station_a,
            station_b
        )

        if not section:
            return None

        return section.get(
            "travel_time",
            0
        )


    # ========================================================
    # CLEAN EXPIRED RESERVATIONS
    # ========================================================

    def cleanup(self):

        now = self.simulator.simulation_time

        for section_id in list(
            self.reservations.keys()
        ):

            active = []

            for reservation in self.reservations[
                section_id
            ]:

                if reservation["exit_time"] > now:

                    active.append(
                        reservation
                    )

            if active:

                self.reservations[
                    section_id
                ] = active

            else:

                del self.reservations[
                    section_id
                ]


    # ========================================================
    # CURRENT OCCUPANCY
    # ========================================================

    def get_occupancy(
        self,
        station_a,
        station_b
    ):

        self.cleanup()

        section_id = section_key(
            station_a,
            station_b
        )

        return self.reservations.get(
            section_id,
            []
        )


    # ========================================================
    # AVAILABLE CAPACITY
    # ========================================================

    def available_capacity(
        self,
        station_a,
        station_b
    ):

        capacity = self.get_capacity(
            station_a,
            station_b
        )

        if capacity is None:
            return 0

        occupied = len(
            self.get_occupancy(
                station_a,
                station_b
            )
        )

        return max(
            0,
            capacity - occupied
        )


    # ========================================================
    # CAN TRAIN ENTER?
    # ========================================================

    def can_enter(
        self,
        station_a,
        station_b
    ):

        return (
            self.available_capacity(
                station_a,
                station_b
            ) > 0
        )


    # ========================================================
    # RESERVE SECTION
    # ========================================================

    def reserve_section(
        self,
        train_no,
        station_a,
        station_b
    ):

        self.cleanup()

        if not self.can_enter(
            station_a,
            station_b
        ):

            return {
                "success": False,
                "reason": "SECTION_CAPACITY",
                "occupied_by": [
                    r["train_no"]
                    for r in self.get_occupancy(
                        station_a,
                        station_b
                    )
                ]
            }


        travel_time = self.get_travel_time(
            station_a,
            station_b
        )

        if travel_time is None:

            return {
                "success": False,
                "reason": "SECTION_NOT_FOUND",
                "occupied_by": []
            }


        now = self.simulator.simulation_time

        exit_time = (
            now +
            timedelta(
                minutes=travel_time
            )
        )

        section_id = section_key(
            station_a,
            station_b
        )

        if section_id not in self.reservations:

            self.reservations[
                section_id
            ] = []


        self.reservations[
            section_id
        ].append({

            "train_no": train_no,

            "from": station_a,

            "to": station_b,

            "entry_time": now,

            "exit_time": exit_time
        })


        return {

            "success": True,

            "train_no": train_no,

            "section": (
                station_a,
                station_b
            ),

            "entry_time": now,

            "exit_time": exit_time,

            "travel_time": travel_time
        }


    # ========================================================
    # WHEN WILL SECTION BECOME AVAILABLE?
    # ========================================================

    def next_available_time(
        self,
        station_a,
        station_b
    ):

        self.cleanup()

        capacity = self.get_capacity(
            station_a,
            station_b
        )

        if capacity is None:

            return None


        occupancy = self.get_occupancy(
            station_a,
            station_b
        )


        # Section already has free capacity

        if len(occupancy) < capacity:

            return self.simulator.simulation_time


        # Sort by earliest exit

        exit_times = sorted(
            r["exit_time"]
            for r in occupancy
        )


        return exit_times[
            capacity - 1
        ]


    # ========================================================
    # WAIT TIME
    # ========================================================

    def required_wait(
        self,
        station_a,
        station_b
    ):

        available_at = self.next_available_time(
            station_a,
            station_b
        )

        if available_at is None:

            return None


        now = self.simulator.simulation_time

        wait = (
            available_at - now
        ).total_seconds() / 60


        return max(
            0,
            int(wait)
        )


    # ========================================================
    # SECTION STATUS
    # ========================================================

    def section_status(
        self,
        station_a,
        station_b
    ):

        occupancy = self.get_occupancy(
            station_a,
            station_b
        )

        capacity = self.get_capacity(
            station_a,
            station_b
        )

        available_at = self.next_available_time(
            station_a,
            station_b
        )


        return {

            "section": (
                station_a,
                station_b
            ),

            "capacity": capacity,

            "occupied": len(
                occupancy
            ),

            "available_capacity":
                max(
                    0,
                    capacity - len(
                        occupancy
                    )
                ),

            "occupied_by": [
                r["train_no"]
                for r in occupancy
            ],

            "available_at":
                available_at,

            "wait_minutes":
                self.required_wait(
                    station_a,
                    station_b
                )
        }


    # ========================================================
    # ALL ACTIVE SECTIONS
    # ========================================================

    def network_status(self):

        self.cleanup()

        result = []

        for section_id in self.reservations:

            reservations = self.reservations[
                section_id
            ]

            if not reservations:
                continue

            station_a, station_b = section_id

            result.append(
                self.section_status(
                    station_a,
                    station_b
                )
            )

        return result

    def release_expired(self):

        released = []

        for section_key, reservations in list(
            self.reservations.items()
        ):

            remaining = []

            for reservation in reservations:

                if reservation["exit_time"] <= self.current_time:

                    released.append({
                        "train_no": reservation["train_no"],
                        "section": section_key
                    })

                else:
                    remaining.append(reservation)

            self.reservations[section_key] = remaining

        return released


    def advance_time(self, minutes):

        self.current_time += timedelta(
            minutes=minutes
        )

        released = self.release_expired()

        return {
            "current_time": self.current_time,
            "released": released
        }

    def get_section_status(self, from_station, to_station):
        """
        Public alias that delegates to section_status().
        Replaced broken implementation that referenced
        self.sections (never initialized).
        """
        return self.section_status(from_station, to_station)


    def release_train(self, train_no):
    

        released = 0

        for section_id in list(self.reservations.keys()):

            reservations = self.reservations[section_id]

            remaining = []

            for reservation in reservations:

                if reservation["train_no"] == train_no:
                    released += 1
                else:
                    remaining.append(reservation)

            if remaining:
                self.reservations[section_id] = remaining

            else:
                del self.reservations[section_id]

        return released