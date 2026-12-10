"""The settings the tests start from. In the model, only profiles has a default."""

from model.model import WaterAccessModel

TEST_SETTINGS = {
    "network_name": "turin_2x2",
    "time_step_hours": 6,
    "simulation_days": 20,
    "people_per_group": 10,
    "broken_pipe_fraction": 0.4,
    "recovery_days": 30,
    "share_information": True,
    "water_points_per_district": 4,
    "nominal_point_flow_litres_per_hour": 900,
    "collect_group_data": False,
    "water_need_litres_per_person_per_day": 15,
    "rng": None,
    "residents_informed": False,
    "bus_active": False,
    "information_reach": 0.8,
    "schedule_reach": 0.8,
    "bus_capacity": 50,
    "stations_per_day": 4,
    "bus_trips_per_step": 1,
    "manager_weights": {
        "distance": 1.0,
        "unmet_water": 1.0,
        "residents": 1.0,
        "elderly_share": 1.0,
        "days_since_served": 1.0,
    },
    "manager_bias": 0.0,
}


def make_model(**changes):
    """Create a model from TEST_SETTINGS, replacing the settings named in changes."""
    return WaterAccessModel(**{**TEST_SETTINGS, **changes})
