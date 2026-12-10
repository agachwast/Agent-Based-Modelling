"""Checks of our information and bus scenarios."""

import pytest

from model import agent_functions
from model.model import WaterAccessModel
from settings_for_tests import TEST_SETTINGS, make_model

SHORT = {"network_name": "turin_2x2", "simulation_days": 3, "rng": 42}


def run(**parameters):
    model = make_model(**SHORT, **parameters)
    model.run_for(model.number_of_steps)
    return model


def results(model):
    return model.datacollector.get_model_vars_dataframe()


def test_information_with_zero_reach_equals_base():
    informed = run(residents_informed=True, information_reach=0.0)
    assert results(informed).equals(results(run()))


def test_bus_without_capacity_carries_nobody():
    model = run(bus_active=True, bus_capacity=0)
    assert results(model)["Bus riders (groups)"].sum() == 0


def test_group_without_a_point_walks_to_a_reachable_bus_stop():
    model = make_model(**SHORT, bus_active=True, bus_capacity=0)  # No rides.
    without_point = []
    for group in list(model.groups)[:200]:
        group.known_water_point = None
        group.knows_schedule = True
        without_point.append(group)
    model.step()
    stops = set(model.bus_managers[0].served_stations)
    walkers = [g for g in without_point if g.chosen_water_point is not None]
    assert walkers
    for group in walkers:
        assert group.chosen_water_point in stops & set(group.reachable_point_distances_m)


def test_informed_groups_choose_a_reachable_working_point_if_there_is_one():
    model = make_model(**SHORT, residents_informed=True, information_reach=0.8)
    assert sum(g.informed for g in model.groups) == round(0.8 * len(model.groups))
    model.step()
    working = set(model.municipalities[0].working_points)
    for group in model.groups:
        reachable = working & set(group.reachable_point_distances_m)
        if group.informed and reachable and group.chosen_water_point is not None:
            assert group.chosen_water_point in reachable
        if group.informed and not reachable and group.chosen_water_point is not None:
            assert False, "An informed group without a working point in reach stays home."


def test_informed_group_without_water_in_reach_goes_to_a_bus_stop():
    model = make_model(**SHORT, residents_informed=True, bus_active=True)
    model.step()
    working = set(model.municipalities[0].working_points)
    stops = set(model.bus_managers[0].served_stations)
    for group in model.groups:
        reachable = set(group.reachable_point_distances_m)
        if group.informed and not reachable & working and reachable & stops:
            assert group.known_water_point in stops | {None}


def test_bus_respects_capacity_and_water_limits():
    model = make_model(**SHORT, bus_active=True, bus_capacity=30, stations_per_day=2)
    for _ in range(model.number_of_steps):
        model.step()
        assert 0 <= model.bus_passengers <= 2 * 30 + 0.000001
        assert min(model.remaining_water_litres.values()) >= -0.000001
        assert min(g.unmet_water_litres for g in model.groups) >= -0.000001


def test_route_is_chosen_once_per_day():
    model = run(bus_active=True, stations_per_day=2)
    history = model.bus_managers[0].route_history
    assert len(history) == 3
    assert all(len(set(day)) == 2 for day in history)


def test_group_walking_to_a_stop_boards_without_asking_for_water():
    model = make_model(**SHORT, bus_active=True, bus_capacity=0)
    for group in model.groups:
        group.known_water_point = None
        group.knows_schedule = True
    model.step()
    walkers = [g for g in model.groups if g.chosen_water_point is not None]
    assert walkers
    assert all(g.boards_directly and g.collected_water_litres == 0 for g in walkers)


def test_rider_with_water_keeps_the_point_it_started_from():
    model = make_model(**SHORT, bus_active=True, bus_trips_per_step=3)
    started = {g: g.known_water_point for g in model.groups}
    model.step()
    destinations = set(model.bus_managers[0].destinations.values())
    riders = [
        g
        for g in model.groups
        if g.collected_water_litres > 0 and g.chosen_water_point in destinations
        and g.chosen_water_point != started[g]
    ]
    assert riders
    for group in riders:
        if group.boards_directly:
            assert group.known_water_point is None
        else:
            assert group.known_water_point == started[group]


def test_only_groups_that_found_no_water_at_a_stop_board(monkeypatch):
    model = make_model(**SHORT, bus_active=True, bus_trips_per_step=3)
    manager = model.bus_managers[0]
    rides = []
    original = agent_functions.ride_bus

    def record(group, destination):
        assert group.chosen_water_point in manager.served_stations
        assert group.boards_directly or group.collected_water_litres <= 0.000001
        rides.append(group)
        original(group, destination)

    monkeypatch.setattr(agent_functions, "ride_bus", record)
    model.step()
    assert rides and len(rides) == len(set(rides))


def test_default_bus_serves_four_different_stops():
    model = run(bus_active=True)
    manager = model.bus_managers[0]
    assert model.bus_capacity == 50
    assert all(len(set(day)) == 4 for day in manager.route_history)
    for stop, destination in manager.destinations.items():
        assert stop != destination


def test_twenty_minute_steps_cover_six_days():
    model = make_model(time_step_hours=1 / 3, simulation_days=6, bus_active=True, rng=42)
    assert model.number_of_steps == 6 * 72
    model.run_for(model.number_of_steps)
    assert model.elapsed_days == 6
    assert len(model.bus_managers[0].route_history) == 6


def test_days_since_served_rotates_the_route():
    only_waiting_time = {"days_since_served": 1.0}
    model = run(bus_active=True, stations_per_day=1, manager_weights=only_waiting_time)
    served = [day[0] for day in model.bus_managers[0].route_history]
    assert len(set(served)) == len(served)


def test_more_trips_per_step_carry_more_people_within_capacity():
    settings = {**SHORT, "time_step_hours": 1, "bus_active": True, "bus_capacity": 15}
    one = make_model(**settings)
    six = make_model(**settings, bus_trips_per_step=6)
    one.step()
    six.step()
    assert one.bus_passengers < six.bus_passengers <= 4 * 6 * 15 + 0.000001


def test_group_without_point_stays_home_if_no_bus_stop_is_in_reach():
    model = make_model(**SHORT, bus_active=True, bus_capacity=0)
    for group in model.groups:
        group.known_water_point = None
        group.knows_schedule = True
    model.step()
    stops = set(model.bus_managers[0].served_stations)
    for group in model.groups:
        if not stops & set(group.reachable_point_distances_m):
            assert group.chosen_water_point is None


def test_group_that_fails_to_board_forgets_the_point():
    model = make_model(**SHORT, bus_active=True, bus_capacity=0)  # Nobody can board.
    model.step()
    stops = set(model.bus_managers[0].served_stations)
    failed = [g for g in model.groups if g.chosen_water_point in stops and g.unmet_water_litres > 0]
    assert failed
    for group in failed:
        assert group.known_water_point is None


def test_group_whose_point_has_no_bus_walks_to_a_reachable_stop_at_once():
    model = make_model(**SHORT, bus_active=True, bus_capacity=0)
    model.step()
    stops = set(model.bus_managers[0].served_stations)
    moved = [g for g in model.groups if g.boards_directly and g.known_water_point is None]
    assert moved
    for group in moved:
        assert group.chosen_water_point in stops & set(group.reachable_point_distances_m)


def test_share_of_groups_that_know_the_schedule():
    model = make_model(**SHORT, bus_active=True, schedule_reach=0.8)
    assert sum(g.knows_schedule for g in model.groups) == round(0.8 * len(model.groups))
    assert not any(g.knows_schedule for g in make_model(**SHORT).groups)


def test_group_that_does_not_know_the_schedule_never_walks_to_a_stop_to_board():
    model = make_model(**SHORT, bus_active=True, schedule_reach=0.0)
    for group in model.groups:
        group.known_water_point = None
    model.step()
    assert all(g.chosen_water_point is None and not g.boards_directly for g in model.groups)


def test_group_that_does_not_know_the_schedule_still_boards_a_bus_at_its_point():
    model = make_model(**SHORT, bus_active=True, schedule_reach=0.0, bus_trips_per_step=3)
    model.step()
    assert model.bus_riders > 0
    assert not any(g.boards_directly for g in model.groups)


def test_only_profiles_has_a_default_setting():
    assert "profiles" not in TEST_SETTINGS
    assert set(make_model().profiles) == {"elderly", "other"}
    with pytest.raises(TypeError):
        WaterAccessModel()
    for name in TEST_SETTINGS:
        incomplete = {key: value for key, value in TEST_SETTINGS.items() if key != name}
        with pytest.raises(TypeError, match=name):
            WaterAccessModel(**incomplete)
