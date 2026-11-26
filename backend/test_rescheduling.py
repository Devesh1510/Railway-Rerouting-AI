from multi_train_simulator import MultiTrainSimulator
from decision_engine import DecisionEngine
from rescheduling_engine import ReschedulingEngine

from network import (
    set_section_status,
    initialize_sections
)


# ============================================================
# RESET NETWORK
# ============================================================

initialize_sections()


# ============================================================
# CREATE SIMULATOR
# ============================================================

simulator = MultiTrainSimulator()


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
# MOVE TRAINS
# ============================================================

print()
print("=" * 60)
print("SIMULATION")
print("=" * 60)


for step in range(3):

    print()
    print(f"--- STEP {step + 1} ---")

    results = simulator.move_all_trains()

    for result in results:

        print(result)


# ============================================================
# CREATE AI ENGINE
# ============================================================

decision_engine = DecisionEngine(
    simulator
)


# ============================================================
# CREATE RESCHEDULING ENGINE
# ============================================================

rescheduler = ReschedulingEngine(
    simulator,
    decision_engine
)


# ============================================================
# AI DECISION
# ============================================================

print()
print("=" * 60)
print("AI DECISION ANALYSIS")
print("=" * 60)


decision_result = (
    decision_engine.analyse_network()
)

print(decision_result)


# ============================================================
# RESCHEDULING PLAN
# ============================================================

print()
print("=" * 60)
print("DYNAMIC RESCHEDULING PLAN")
print("=" * 60)


plan = (
    rescheduler.analyze_and_plan()
)

for item in plan.get("plans", []):

    print()
    print(
        f"TRAIN: {item['train_no']}"
    )

    print(
        f"ACTION: {item['action']}"
    )

    print(
        f"PRIORITY: {item.get('priority')}"
    )

    print(
        f"SCORE: {item.get('score')}/100"
    )

    if item["action"] == "HOLD":

        print(
            f"HOLD: "
            f"{item.get('hold_minutes')} minutes"
        )

    if item["action"] == "REROUTE":

        print(
            "ROUTE:",
            " → ".join(
                item["route"]
            )
        )

        print(
            "CONGESTION:",
            item.get("congestion")
        )

    print(
        "REASON:",
        item.get("reason")
    )


# ============================================================
# FINAL PLAN
# ============================================================

print()
print("=" * 60)
print("FINAL RESCHEDULING PLAN")
print("=" * 60)

print(plan)