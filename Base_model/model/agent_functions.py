"""
The behaviour rules of the resident groups.

This file defines what a group does during a step. Edit these functions to change its
decisions. ResidentGroup in agents.py calls one function per rule. The model in model.py
calls the rules in the order shown below during each step.


What is in this file, from top to bottom
----------------------------------------
find_nearest_point()  Returns the nearest water point within walking distance.
choose_water_point()  The group uses home water and walks to its known point if it needs more.
collect_water()       The group takes water at the point and forgets the point if it was empty.
learn_from_contacts() A group without a known point learns about one from a social contact.
observe_city()        The municipality records the share of groups without a known point.

The rules are deliberately naive. A group knows one point and accepts every contact
report. It cannot see queues and forgets a point after one visit without water.

Each function receives the group as group. The attribute group.model refers to the shared
model. Lines that use Mesa have comments starting with "Mesa:".
"""


def find_nearest_point(point_distances_m):
    """Return the nearest point from {point: metres}, or None if the dictionary is empty."""
    nearest_point = None
    shortest_distance_m = None
    for point_name in point_distances_m:
        distance_m = point_distances_m[point_name]
        # This point is closer.
        if shortest_distance_m is None or distance_m < shortest_distance_m:
            shortest_distance_m = distance_m
            nearest_point = point_name
    return nearest_point


def choose_water_point(group):
    """Use home water first, then walk to the known point if more water is needed."""
    group.move_to(group.home_cell)  # Mesa: The group starts every step at home.

    # Water need is people * litres per person per day * hours / 24.
    # For example, 10 people need 10 * 15 * 6 / 24 = 37.5 litres in a six-hour step.
    group.water_need_litres = (
        group.population
        # Mesa: group.model gives access to the shared model.
        * group.model.water_need_litres_per_person_per_day
        * group.model.time_step_hours
        / 24
    )
    # The group receives its water need multiplied by its home junction's supply fraction.
    # For example, a fraction of 0.6 supplies 37.5 * 0.6 = 22.5 litres at home.
    group.home_water_litres = (
        group.water_need_litres
        * group.model.infrastructure.home_supply_fraction[group.home_junction]
    )
    # In this example, 37.5 - 22.5 litres remain unmet.
    group.unmet_water_litres = group.water_need_litres - group.home_water_litres
    group.collected_water_litres = 0.0  # The group clears the previous step's visit.
    group.chosen_water_point = None
    group.boards_directly = False

    # If the group still needs water, it walks to its known point within this step.
    # Amounts below 0.000001 litres count as zero because they result from rounding.
    if group.unmet_water_litres > 0.000001:
        if group.known_water_point is not None:
            group.chosen_water_point = group.known_water_point
        elif group.model.bus_active and group.knows_schedule:
            # A group without a known point checks the bus schedule. If a bus stop is within
            # reach, it walks there and tries to board the bus without asking for water.
            # Otherwise it stays home. A group that doesn't know the schedule stays home.
            stop = find_nearest_bus_stop(group)
            if stop is not None:
                group.chosen_water_point = stop
                group.boards_directly = True
    if group.chosen_water_point is not None:
        # Mesa: The group moves to the water point.
        group.move_to(group.model.water_space[group.chosen_water_point])


def collect_water(group):
    """Collect the water still needed, up to the amount left at the chosen point."""
    if group.chosen_water_point is None:  # A group staying home does not collect water at a point.
        return
    if group.boards_directly:  # A group at a bus stop only to board does not ask for water.
        return

    point_name = group.chosen_water_point
    # The point records all requested water, even if requests exceed its supply.
    # This total resets to zero each step and appears in the water-point figure.
    group.model.requested_water_litres[point_name] += group.unmet_water_litres

    # The group collects the water it still needs, up to the amount left at the point.
    # For example, min(15, 8) = 8 litres. Groups collect in a random order. If the point is
    # overcrowded, groups later in the order may get no water.
    group.collected_water_litres = min(
        group.unmet_water_litres, group.model.remaining_water_litres[point_name]
    )
    # Collection reduces both the water left at the point and the group's unmet need.
    group.model.remaining_water_litres[point_name] -= group.collected_water_litres
    group.unmet_water_litres -= group.collected_water_litres

    # After an empty visit, the group forgets the point. It stays home until a contact
    # reports another point.
    if group.collected_water_litres <= 0.000001:
        group.known_water_point = None


def learn_from_contacts(group):
    """Let a group without a known point learn about one from a social contact."""
    # A group with a known point does not ask contacts for another.
    if group.known_water_point is not None:
        return

    # Each contact reports where it collected water in the last step. A group cannot
    # pass on a newly learned point in the same exchange because it has not visited it.
    reported_points = []
    for contact in group.contacts:
        # The contact collected water in the last step.
        if contact.collected_water_litres > 0.000001:
            point_name = contact.chosen_water_point
            if point_name in group.reachable_point_distances_m:  # The group can walk there.
                reported_points.append(point_name)

    # The group accepts one randomly chosen report, without information about queues.
    # Two reports of the same point make it twice as likely to be chosen as one report.
    if len(reported_points) > 0:
        # Mesa: group.random uses the model's random-number generator. The seed therefore
        # determines this choice.
        group.known_water_point = group.random.choice(reported_points)


def observe_city(municipality):
    """Let the municipality record the percentage of groups without a known water point."""
    # The model calculates this percentage just before the municipality observes it.
    # Recording the observation does not change the run.
    municipality.observed_groups_without_point_percent = (
        municipality.model.groups_without_point_percent
    )


# =========================================================================================
# Scenario rules: information to residents and the bus
# =========================================================================================


def collect_information(municipality):
    """Let the municipality record which water points currently supply water."""
    infrastructure = municipality.model.infrastructure
    municipality.working_points = [
        point_name
        for point_name in infrastructure.water_points
        if infrastructure.current_point_flow_litres_per_hour[point_name] > 0.000001
    ]


def receive_information(group):
    """Let an informed group pick the nearest working point in reach, or know no point."""
    if not group.informed:
        return
    municipality = group.model.municipalities[0]
    target = find_nearest_point(
        {
            point_name: distance_m
            for point_name, distance_m in group.reachable_point_distances_m.items()
            if point_name in municipality.working_points
        }
    )
    # The group checks again in every step. Without a working point in reach it knows no
    # point. Then it stays home, or, if buses run, walks to a bus stop (choose_water_point).
    group.known_water_point = target


def find_nearest_bus_stop(group):
    """Return today's nearest bus stop within walking distance, or None."""
    served_stations = group.model.bus_managers[0].served_stations
    return find_nearest_point(
        {
            point_name: distance_m
            for point_name, distance_m in group.reachable_point_distances_m.items()
            if point_name in served_stations
        }
    )


def find_groups_within_walking_distance(model):
    """Return {water point: [groups that can walk there from home]}."""
    station_groups = {point_name: [] for point_name in model.infrastructure.water_points}
    for group in model.groups:
        for point_name in group.reachable_point_distances_m:
            station_groups[point_name].append(group)
    return station_groups


def find_destination(manager, station):
    """Return the working point nearest to the station, other than the station itself."""
    working_points = manager.model.municipalities[0].working_points
    return find_nearest_point(
        {
            name: manager.model.infrastructure.distance_m(station, name)
            for name in working_points
            if name != station
        }
    )


def score_stations(manager):
    """Return {station: score} for every station that the bus can usefully serve."""
    model = manager.model
    working_points = model.municipalities[0].working_points
    factors = {}
    for station, groups in manager.station_groups.items():
        # A station nobody can walk to, or without any destination, cannot be served.
        if not groups or find_destination(manager, station) is None:
            continue
        residents = sum(group.population for group in groups)
        elderly = sum(group.population for group in groups if group.profile == "elderly")
        # A working station is its own nearest working point, so its distance is 0.
        distance_m = 0.0
        if station not in working_points:
            distance_m = model.infrastructure.distance_m(
                station, find_destination(manager, station)
            )
        factors[station] = {
            "distance": distance_m,
            "unmet_water": manager.unmet_since_choice[station],
            "residents": residents,
            "elderly_share": elderly / residents,
            # Today's day number is the number of routes chosen before today.
            "days_since_served": len(manager.route_history) - manager.last_served_day[station],
        }

    scores = {station: 0.0 for station in factors}
    for factor_name, weight in model.manager_weights.items():
        # Metres, litres and people have different units. Dividing by the largest value
        # puts every factor on a scale from 0 to 1.
        largest = max((values[factor_name] for values in factors.values()), default=0)
        if largest > 0:
            for station in factors:
                scores[station] += weight * factors[station][factor_name] / largest
    for station in scores:
        scores[station] += model.manager_bias * manager.personal_preference[station]
    return scores


def choose_stations(manager):
    """Serve the highest-scoring station(s) today and fix each destination."""
    scores = score_stations(manager)
    ranked = sorted(scores, key=scores.get, reverse=True)
    manager.served_stations = ranked[: manager.model.stations_per_day]
    manager.destinations = {
        station: find_destination(manager, station) for station in manager.served_stations
    }
    for station in manager.served_stations:
        manager.last_served_day[station] = len(manager.route_history)
    manager.route_history.append(list(manager.served_stations))
    # The manager starts counting the unmet water of the new day.
    manager.unmet_since_choice = {station: 0.0 for station in manager.station_groups}


def run_bus(manager):
    """Run every bus trip of this step, then note the water still missing."""
    model = manager.model
    # A group waits at a stop if it walked there in this step and still needs water. It
    # either came to board, or asked for water and got none. All queues form before the
    # first trip, so a group rides at most once.
    # A group that knows the schedule and whose point has no bus checks it right away. If a stop is within
    # reach, it goes there to board. Otherwise it goes home.
    for group in model.groups:
        if (
            group.chosen_water_point is not None
            and not group.boards_directly
            and group.knows_schedule
            and group.chosen_water_point not in manager.served_stations
            and group.unmet_water_litres > 0.000001
            and group.collected_water_litres <= 0.000001
        ):
            stop = find_nearest_bus_stop(group)
            if stop is not None:
                group.chosen_water_point = stop
                group.boards_directly = True
                group.move_to(model.water_space[stop])  # Mesa: The group walks to the stop.

    queues = {}
    for station in manager.served_stations:
        queues[station] = [
            group
            for group in manager.station_groups[station]
            if group.chosen_water_point == station
            and group.unmet_water_litres > 0.000001
            and (group.boards_directly or group.collected_water_litres <= 0.000001)
        ]
        model.scenario_random.shuffle(queues[station])  # Boarding order is random.

    for _trip in range(model.bus_trips_per_step):
        # The stop with the highest score runs first, so its riders collect first.
        for station in manager.served_stations:
            free_seats = model.bus_capacity
            still_waiting = []
            for group in queues[station]:
                # Groups travel together. One that does not fit waits for the next trip.
                if group.population <= free_seats + 0.000001:
                    free_seats -= group.population
                    ride_bus(group, manager.destinations[station])
                else:
                    still_waiting.append(group)
            queues[station] = still_waiting
    # Groups still waiting after the last trip fail to board. They go home and forget the
    # point (a group that asked for water and got none has done so already).
    for station in manager.served_stations:
        for group in queues[station]:
            group.known_water_point = None

    for station, groups in manager.station_groups.items():
        manager.unmet_since_choice[station] += sum(g.unmet_water_litres for g in groups)


def ride_bus(group, destination):
    """Bring one group to the destination, where it collects the water that is left."""
    model = group.model
    start_point = group.chosen_water_point
    group.chosen_water_point = destination
    group.move_to(model.water_space[destination])  # Mesa: The group moves with the bus.
    model.requested_water_litres[destination] += group.unmet_water_litres
    group.collected_water_litres = min(
        group.unmet_water_litres, model.remaining_water_litres[destination]
    )
    model.remaining_water_litres[destination] -= group.collected_water_litres
    group.unmet_water_litres -= group.collected_water_litres
    model.bus_riders += 1
    model.bus_passengers += group.population
    model.bus_water_litres += group.collected_water_litres
    # A group that got water at the destination keeps the point it started from. A group
    # that asked for water at that point and got none had forgotten it, so it takes it back.
    # A group that came only to board knows no point. With no water, the group knows none.
    # Contacts who can walk to the destination may learn it from a rider, through the base
    # sharing rule.
    if group.collected_water_litres > 0.000001:
        if not group.boards_directly:
            group.known_water_point = start_point
    else:
        group.known_water_point = None  # The ride brought no water: forget the point.
