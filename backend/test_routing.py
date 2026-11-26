from network import set_section_status
from routing import find_route, find_alternative_routes


print("\n==============================")
print("NORMAL NETWORK")
print("==============================")

route = find_route(
    "Daund",
    "Pune"
)

print(route)


print("\n==============================")
print("BLOCK URULI → HADAPSAR")
print("==============================")

set_section_status(
    "Uruli",
    "Hadapsar",
    "BLOCKED",
    "Track obstruction"
)

route = find_route(
    "Daund",
    "Pune"
)

print(route)


print("\n==============================")
print("ALTERNATIVE ROUTES")
print("==============================")

routes = find_alternative_routes(
    "Daund",
    "Pune",
    max_routes=3
)

for index, route in enumerate(routes, 1):

    print(
        f"\nRoute {index}:"
    )

    print(
        " → ".join(route["route"])
    )

    print(
        f"Travel time: {route['travel_time']} min"
    )

    print(
        f"Distance: {route['distance']} km"
    )