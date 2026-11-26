from multi_train_simulator import MultiTrainSimulator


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


# ============================================================
# INITIAL STATE
# ============================================================

print("\n==============================")
print("INITIAL NETWORK")
print("==============================")

for train in simulator.get_all_status():

    print(
        train["train_no"],
        "->",
        train["current_route"]
    )


# ============================================================
# MOVE TRAINS
# ============================================================

print("\n==============================")
print("MOVING TRAINS")
print("==============================")


for step in range(3):

    print(
        f"\n--- SIMULATION STEP {step + 1} ---"
    )

    simulator.advance_time(10)

    movements = simulator.move_all_trains()

    for movement in movements:

        print(movement)


# ============================================================
# SECTION CONFLICTS
# ============================================================

print("\n==============================")
print("SECTION CONFLICTS")
print("==============================")

conflicts = (
    simulator.find_section_conflicts()
)

if conflicts:

    for conflict in conflicts:

        print(conflict)

else:

    print(
        "No section conflicts detected."
    )


# ============================================================
# FINAL STATE
# ============================================================

print("\n==============================")
print("FINAL NETWORK STATE")
print("==============================")

for train in simulator.get_all_status():

    print(train)