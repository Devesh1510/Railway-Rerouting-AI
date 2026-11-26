from multi_train_simulator import MultiTrainSimulator
from decision_engine import DecisionEngine
from decision_executor import DecisionExecutor


simulator = MultiTrainSimulator()


# ============================================================
# CREATE TRAINS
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
# CREATE CONGESTION
# ============================================================

print("\n")
print("=" * 60)
print("SIMULATION")
print("=" * 60)


for step in range(3):

    print(
        f"\n--- STEP {step + 1} ---"
    )

    results = simulator.move_all_trains()

    for result in results:

        print(result)


# ============================================================
# AI DECISION
# ============================================================

print("\n")
print("=" * 60)
print("AI DECISION")
print("=" * 60)


engine = DecisionEngine(
    simulator
)

decisions = engine.analyze()


for decision in decisions:

    print("\n", decision)


# ============================================================
# EXECUTE AI DECISIONS
# ============================================================

print("\n")
print("=" * 60)
print("EXECUTING AI DECISIONS")
print("=" * 60)


executor = DecisionExecutor(
    simulator
)

results = executor.execute(
    decisions
)


for result in results:

    print("\n", result)


# ============================================================
# FINAL STATE
# ============================================================

print("\n")
print("=" * 60)
print("FINAL NETWORK STATE")
print("=" * 60)


for train in simulator.get_all_status():

    print(train)