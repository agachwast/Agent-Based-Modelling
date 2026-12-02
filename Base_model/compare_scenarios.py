"""
Compare our four scenarios: Base, S1 (information), S2 (bus) and S3 (both).

Run from Base_model/:  python compare_scenarios.py
Change the settings below to try other values.
"""

import pandas as pd

from model.model import WaterAccessModel

# With 1-hour steps, 6 days are 144 steps. Use 1 / 3 for 20-minute steps.
SETTINGS = {"network_name": "turin_2x2", "time_step_hours": 1, "simulation_days": 3}
SEEDS = [100, 101, 102, 103, 104]
# 8 buses with 50 seats, each making 6 trips per 1-hour step (one per 10 minutes).
BUS = {"bus_active": True, "stations_per_day": 8, "bus_capacity": 50, "bus_trips_per_step": 3}
SCENARIOS = {
    "Base": {},
    "S1 information": {"residents_informed": True},
    "S2 bus": {**BUS},
    "S3 both": {"residents_informed": True, **BUS},
}


def run_once(seed, **parameters):
    """Run one model and return its summary results."""
    model = WaterAccessModel(rng=seed, **SETTINGS, **parameters)
    model.run_for(model.number_of_steps)
    data = model.datacollector.get_model_vars_dataframe().iloc[1:]  # Skip the start row.
    result = {
        "Unmet water (1000 L)": model.total_unmet_water_litres / 1000,
        "Need met (%)": data["Water need met (%)"].mean(),
        "Need met, elderly (%)": data["Water need met, elderly (%)"].mean(),
        "Need met, other (%)": data["Water need met, other (%)"].mean(),
    }
    if model.bus_active:
        manager = model.bus_managers[0]
        result["Bus riders per step (groups)"] = data["Bus riders (groups)"].mean()
        result["Bus passengers per step (people)"] = data["Bus passengers (people)"].mean()
        result["Bus water (1000 L)"] = data["Water collected by bus riders (litres)"].sum() / 1000
        result["Different stations served"] = len(
            {station for day in manager.route_history for station in day}
        )
    return result


if __name__ == "__main__":
    rows = [
        {"Scenario": name, "Seed": seed, **run_once(seed, **parameters)}
        for name, parameters in SCENARIOS.items()
        for seed in SEEDS
    ]
    table = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(f"Mean over {len(SEEDS)} seeds, {SETTINGS}\n")
    print(table.groupby("Scenario", sort=False).mean().drop(columns="Seed").T.round(1))
    print("\nUnmet water (1000 L) per seed:")
    print(table.pivot(index="Seed", columns="Scenario", values="Unmet water (1000 L)").round(0))
