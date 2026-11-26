from multi_train_simulator import (
    MultiTrainSimulator
)


print("=" * 60)
print("INTEGRATED MULTI-TRAIN SIMULATION")
print("=" * 60)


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
# INITIAL ROUTES
# ============================================================

print("\nINITIAL ROUTES")

for train in simulator.trains.values():

    print(
        train.train_no,
        "->",
        train.current_route
    )


# ============================================================
# SIMULATION
# ============================================================

print("\n")
print("=" * 60)
print("MOVING TRAINS")
print("=" * 60)


for step in range(1, 5):

    print(
        f"\n--- SIMULATION STEP {step} ---"
    )

    results = (
        simulator.move_all_trains()
    )

    for result in results:

        print(result)


# ============================================================
# SECTION STATUS
# ============================================================

print("\n")
print("=" * 60)
print("SECTION STATUS")
print("=" * 60)


print(
    simulator.get_section_status(
        "Solapur",
        "Daund"
    )
)


# ============================================================
# CONFLICTS
# ============================================================

print("\n")
print("=" * 60)
print("SECTION CONFLICTS")
print("=" * 60)


conflicts = (
    simulator.find_section_conflicts()
)


if conflicts:

    for conflict in conflicts:

        print(conflict)

else:

    print(
        "No section conflicts."
    )


# ============================================================
# NETWORK STATUS
# ============================================================

print("\n")
print("=" * 60)
print("NETWORK STATUS")
print("=" * 60)


network_status = (
    simulator.get_network_status()
)


print(
    "Simulation time:",
    network_status[
        "simulation_time"
    ]
)


print("\nACTIVE SECTIONS")

for section in network_status[
    "sections"
]:

    print(section)


print("\nTRAIN STATUS")

for train in network_status[
    "trains"
]:

    print(train)