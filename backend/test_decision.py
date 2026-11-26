# test_decision.py

from multi_train_simulator import MultiTrainSimulator
from decision_engine import DecisionEngine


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
print("MOVING TRAINS")
print("=" * 60)


for step in range(3):

    print()
    print(
        f"--- SIMULATION STEP {step + 1} ---"
    )

    results = simulator.move_all_trains()

    for result in results:

        print(result)


# ============================================================
# AI DECISION ENGINE
# ============================================================

print()
print("=" * 60)
print("AI DECISION ENGINE")
print("=" * 60)


engine = DecisionEngine(
    simulator
)


analysis = engine.analyse_network()


print()


if analysis["decisions"]:

    for decision in analysis["decisions"]:

        print(
            "TRAIN:",
            decision["train_no"]
        )

        print(
            "DECISION:",
            decision["decision"]
        )

        print(
            "REASON:",
            decision["reason"]
        )

        print(
            "CONFIDENCE:",
            f"{decision['confidence']}%"
        )

        print(
            "SECTION:",
            decision.get(
                "section"
            )
        )

        print(
            "OCCUPIED BY:",
            decision.get(
                "occupied_by"
            )
        )

        print(
            "ALTERNATIVE ROUTE:",
            decision.get(
                "alternative_route"
            )
        )

        print(
            "ALTERNATIVE TIME:",
            decision.get(
                "alternative_travel_time"
            )
        )

        print()


else:

    print(
        analysis["message"]
    )


# ============================================================
# FINAL NETWORK STATE
# ============================================================

print()
print("=" * 60)
print("FINAL NETWORK STATE")
print("=" * 60)

for status in simulator.get_all_status():

    print(status)