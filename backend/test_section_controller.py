from multi_train_simulator import MultiTrainSimulator
from section_controller import SectionController


print("=" * 60)
print("TIME-AWARE SECTION CONTROLLER TEST")
print("=" * 60)


# ============================================================
# CREATE SIMULATOR
# ============================================================

simulator = MultiTrainSimulator()

controller = SectionController(
    simulator
)


# ============================================================
# RESERVE SOLAPUR → DAUND
# ============================================================

print("\nRESERVING SECTION")

result = controller.reserve_section(
    "12169",
    "Solapur",
    "Daund"
)

print(result)


# ============================================================
# CHECK SECTION
# ============================================================

print("\nSECTION STATUS")

print(
    controller.section_status(
        "Solapur",
        "Daund"
    )
)


# ============================================================
# TRY ANOTHER TRAIN
# ============================================================

print("\nSECOND TRAIN")

result = controller.reserve_section(
    "12158",
    "Solapur",
    "Daund"
)

print(result)


# ============================================================
# TRY THIRD TRAIN
# ============================================================

print("\nTHIRD TRAIN")

result = controller.reserve_section(
    "11301",
    "Solapur",
    "Daund"
)

print(result)


# ============================================================
# WAIT TIME
# ============================================================

print("\nWAIT INFORMATION")

print(
    "Required wait:",
    controller.required_wait(
        "Solapur",
        "Daund"
    ),
    "minutes"
)


# ============================================================
# NETWORK STATUS
# ============================================================

print("\nNETWORK STATUS")

for section in controller.network_status():

    print(section)


# ============================================================
# ADVANCE TIME
# ============================================================

print("\nADVANCING SIMULATION BY 70 MINUTES")

simulator.advance_time(70)


# ============================================================
# CHECK AGAIN
# ============================================================

print("\nSECTION STATUS AFTER 70 MINUTES")

print(
    controller.section_status(
        "Solapur",
        "Daund"
    )
)


# ============================================================
# TRY THIRD TRAIN AGAIN
# ============================================================

print("\nTRYING THIRD TRAIN AGAIN")

result = controller.reserve_section(
    "11301",
    "Solapur",
    "Daund"
)

print(result)


# ============================================================
# FINAL STATUS
# ============================================================

print("\nFINAL SECTION STATUS")

print(
    controller.section_status(
        "Solapur",
        "Daund"
    )
)