# test_traffic_controller.py

from multi_train_simulator import MultiTrainSimulator
from section_controller import (SectionController)

from decision_engine import (DecisionEngine)

from traffic_controller import (TrafficController)


# ============================================================
# HEADER
# ============================================================

print()
print("=" * 60)
print("RAILWAY AI TRAFFIC CONTROLLER TEST")
print("=" * 60)


# ============================================================
# CREATE MULTI TRAIN SIMULATOR
# ============================================================

simulator = MultiTrainSimulator()


# ============================================================
# CREATE SECTION CONTROLLER
# ============================================================

section_controller = SectionController(
    simulator
)


# ============================================================
# CONNECT SECTION CONTROLLER TO SIMULATOR
# ============================================================

simulator.section_controller = section_controller


# ============================================================
# ADD TRAINS
# ============================================================

simulator.add_train(
    "12169",
    "PUNE - SOLAPUR SF",
    "Solapur",
    "Pune",
    priority=5
)

simulator.add_train(
    "12158",
    "SOLAPUR - PUNE HUTATMA EXPRESS",
    "Solapur",
    "Pune",
    priority=4
)

simulator.add_train(
    "11301",
    "BENGALURU UDYAN EXPRESS",
    "Solapur",
    "Pune",
    priority=2
)

simulator.add_train(
    "11010",
    "SINHGAD EXPRESS",
    "Solapur",
    "Pune",
    priority=1
)


# ============================================================
# DECISION ENGINE
# ============================================================

decision_engine = DecisionEngine(
    simulator
)


# ============================================================
# TRAFFIC CONTROLLER
# ============================================================

controller = TrafficController(
    simulator,
    section_controller,
    decision_engine
)


# ============================================================
# INITIAL NETWORK
# ============================================================

print()
print("=" * 60)
print("INITIAL NETWORK")
print("=" * 60)

for train in simulator.trains.values():

    print(
        train.train_no,
        "->",
        train.current_route
    )


# ============================================================
# RUN SIMULATION STEPS
# ============================================================

print()
print("=" * 60)
print("TRAFFIC CONTROL CYCLE")
print("=" * 60)


for step in range(1, 5):

    print()
    print(
        f"--- CONTROL STEP {step} ---"
    )

    result = controller.run_control_cycle(
        advance_minutes=1,
        apply_ai=False
    )

    print()
    print("TRAIN MOVEMENT")

    for item in result[
        "movement"
    ]["results"]:

        print(item)


    print()
    print("AI TRAFFIC ANALYSIS")

    print(
        result["analysis"]
    )


# ============================================================
# APPLY AI DECISIONS
# ============================================================

print()
print("=" * 60)
print("AI DECISION APPLICATION")
print("=" * 60)

analysis = controller.analyze_traffic()

print(analysis)

if analysis.get("decisions"):

    applied = controller.apply_decisions(
        analysis["decisions"]
    )

    print()
    print("APPLIED DECISIONS")

    for result in applied[
        "results"
    ]:

        print(result)

else:

    print(
        "No decisions need to be applied."
    )


# ============================================================
# SECTION STATUS
# ============================================================

print()
print("=" * 60)
print("SECTION STATUS")
print("=" * 60)

try:

    status = controller.get_section_status(
        "Solapur",
        "Daund"
    )

    print(status)

except Exception as exc:

    print(
        "Could not read section status:",
        exc
    )


# ============================================================
# CONFLICTS
# ============================================================

print()
print("=" * 60)
print("SECTION CONFLICTS")
print("=" * 60)

conflicts = controller.get_conflicts()

if conflicts:

    for conflict in conflicts:

        print(conflict)

else:

    print(
        "No section conflicts detected."
    )


# ============================================================
# FINAL NETWORK STATUS
# ============================================================

print()
print("=" * 60)
print("FINAL NETWORK STATUS")
print("=" * 60)

status = controller.get_network_status()

print(
    "Simulation time:",
    status["simulation_time"]
)

print(
    "Train count:",
    status["train_count"]
)

print(
    "Held trains:",
    status["held_train_count"]
)


print()
print("ACTIVE SECTIONS")

for section in status[
    "active_sections"
]:

    print(section)


print()
print("TRAIN STATUS")

for train in status[
    "trains"
]:

    print(train)


print()
print("=" * 60)
print("TRAFFIC CONTROLLER TEST COMPLETE")
print("=" * 60)