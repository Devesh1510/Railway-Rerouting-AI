from routing import find_route, find_route_with_blocked_sections


class Incident:
    def __init__(
        self,
        incident_id,
        incident_type,
        from_station,
        to_station,
        severity="HIGH"
    ):
        self.incident_id = incident_id
        self.incident_type = incident_type
        self.from_station = from_station
        self.to_station = to_station
        self.severity = severity
        self.active = True

    def to_dict(self):
        return {
            "incident_id": self.incident_id,
            "incident_type": self.incident_type,
            "from_station": self.from_station,
            "to_station": self.to_station,
            "severity": self.severity,
            "active": self.active
        }


class IncidentEngine:

    def __init__(self):
        self.incidents = []

    # --------------------------------------------------
    # CREATE INCIDENT
    # --------------------------------------------------

    def create_incident(
        self,
        incident_id,
        incident_type,
        from_station,
        to_station,
        severity="HIGH"
    ):
        incident = Incident(
            incident_id,
            incident_type,
            from_station,
            to_station,
            severity
        )

        self.incidents.append(incident)

        return incident

    # --------------------------------------------------
    # RESOLVE INCIDENT
    # --------------------------------------------------

    def resolve_incident(self, incident_id):

        for incident in self.incidents:

            if incident.incident_id == incident_id:

                incident.active = False

                return True

        return False

    # --------------------------------------------------
    # ACTIVE INCIDENTS
    # --------------------------------------------------

    def get_active_incidents(self):

        return [
            incident
            for incident in self.incidents
            if incident.active
        ]

    # --------------------------------------------------
    # CHECK TRAIN AGAINST INCIDENT
    # --------------------------------------------------

    def is_train_affected(self, train):

        route = train["current_route"]

        for incident in self.get_active_incidents():

            blocked_from = incident.from_station
            blocked_to = incident.to_station

            for i in range(len(route) - 1):

                section_from = route[i]
                section_to = route[i + 1]

                if (
                    section_from == blocked_from
                    and section_to == blocked_to
                ):
                    return True, incident

        return False, None

    # --------------------------------------------------
    # REROUTE TRAIN
    # --------------------------------------------------

    def reroute_train(self, train):

        affected, incident = self.is_train_affected(train)

        if not affected:

            return {
                "success": False,
                "reason": "TRAIN_NOT_AFFECTED"
            }

        current_station = train["current_station"]
        destination = train["destination"]

        blocked_sections = set()

        for blocked in [
            (
                incident.from_station,
                incident.to_station
            )
        ]:
            blocked_sections.add(
                tuple(sorted(blocked))
            )

        result = find_route_with_blocked_sections(
            current_station,
            destination,
            blocked_sections
        )

        if not result:

            return {
                "success": False,
                "reason": "NO_ALTERNATIVE_ROUTE",
                "train_no": train["train_no"]
            }

        old_route = train["current_route"]

        train["current_route"] = result["route"]

        train["rerouted"] = True

        train["reroute_reason"] = (
            f"{incident.incident_type}: "
            f"{incident.from_station} → "
            f"{incident.to_station}"
        )

        old_time = result.get("original_travel_time", 0)
        new_time = result["travel_time"]

        additional_delay = result.get(
            "additional_delay",
            0
        )

        train["delay_minutes"] += additional_delay

        return {
            "success": True,
            "train_no": train["train_no"],
            "incident": incident.to_dict(),
            "old_route": old_route,
            "new_route": result["route"],
            "new_travel_time": new_time,
            "additional_delay": additional_delay,
            "rerouted": True
        }

    # --------------------------------------------------
    # ANALYZE MULTIPLE TRAINS
    # --------------------------------------------------

    def analyze_trains(self, trains):

        results = []

        for train in trains:

            affected, incident = self.is_train_affected(train)

            if affected:

                result = self.reroute_train(train)

                results.append(result)

        return results