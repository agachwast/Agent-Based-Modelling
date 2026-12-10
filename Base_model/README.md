# SEN1211 project: information or buses after a water supply disruption

This is our model for the final project, *Community recovery after a water supply disruption*,
built on the supplied base model. Read this file first. It explains what the model does, how
the code is organised, how to read and change it, and how to run it.

**Research question:** to what extent is unmet water demand during the recovery of a damaged
water network reduced more effectively by informing residents so they can make their own
decisions, or by having a bus manager provide additional connections between water points for
residents to use?

## Contents

| Section | What you find there |
|---|---|
| [1. Model overview](#1-model-overview) | The base model: damage, water points, residents and repairs. |
| [2. Scenarios](#2-scenarios) | What information and buses add, and the assumptions behind them. |
| [3. Architecture of the codebase](#3-architecture-of-the-codebase) | How the files fit together and how the hydraulic simulation runs in the background. |
| [4. How to read and change the codebase](#4-how-to-read-and-change-the-codebase) | In which order to read the code, where to start a change, how to check it and which Mesa tools the code uses. |
| [5. How to run the model and change settings](#5-how-to-run-the-model-and-change-settings) | How to install and run the model, the settings, the map sizes and the results. |

## 1. Model overview

This model looks at how residents of Turin get water after a disaster has damaged the
water network. At the start of a run, some pipes break at random. The model then
calculates how much water still reaches homes and public water points. You can run it on
four maps, from a small part of Turin to the full city.

Residents are not modelled one by one. The residents who live at the same junction are put
into groups, and each group is one agent that decides for all its members. The total
population comes from the map. The setting `people_per_group` sets how many residents a group
holds. Groups are either elderly or other residents, and the main difference between them is
how far they can walk: 300 metres for elderly groups and 1 kilometre for others.

These rules apply in every scenario:

- **Each step** a group starts at home and uses the water that reaches its home.
- **Starting knowledge:** a group knows the nearest point within walking distance, which may
  be broken. If none is in reach, it knows none.
- **Visits:** a group that still needs water walks to the point it knows. Groups collect in a
  random order, and a point has a limited amount of water per step.
- **Memory:** a group that gets some water remembers the point. A group that gets nothing
  forgets it.
- **Contacts:** once a day, a group that knows no point can learn one from a contact who just
  collected water there, if the point is within its walking distance.
- **Repairs:** broken pipes are repaired on a fixed schedule, which improves the supply.

## 2. Scenarios

Two switches give four scenarios.

| Scenario | `residents_informed` | `bus_active` |
|---|---|---|
| Base | `False` | `False` |
| S1 information | `True` | `False` |
| S2 bus | `False` | `True` |
| S3 both | `True` | `True` |

### Information (S1 and S3)

A share of the groups (`information_reach`) knows which water points work. In every step, an
informed group goes to the nearest working point within walking distance. If there is none, it
stays home, or looks for a bus if buses run. The other groups behave as in the base model.

### Bus (S2 and S3)

**The bus manager.** At the start of each day, the manager scores the water points and serves
the highest-scoring ones (`stations_per_day`). The score adds these factors, each scaled from
0 to 1 and weighted by `manager_weights`:

| Factor | Meaning |
|---|---|
| `distance` | Distance to the nearest working point (0 if the point itself works). |
| `unmet_water` | Water missing since the previous choice among groups that can walk to the point. |
| `residents` | Residents who can walk to the point. |
| `elderly_share` | Share of elderly among them. |
| `days_since_served` | Days since a bus last served the point. |

`manager_bias` adds a fixed random personal preference per point. Each served point gets a bus
to the nearest *other* working point. The route stays the same for the whole day.

**The buses.** Each served point has `bus_trips_per_step` trips per step, each carrying at most
`bus_capacity` people. Groups board in random order and travel together.

**The residents.**

| Situation | What the group does |
|---|---|
| Gets water at its point | Goes home and remembers the point. |
| Gets nothing, and a bus runs from that point | Tries to board. |
| Gets nothing, no bus there, knows the schedule | Walks the same step to a bus stop within reach and tries to board. If there is none, goes home. |
| Gets nothing, no bus there, does not know the schedule | Goes home. |
| Knows no point and knows the schedule | Walks to the nearest bus stop within reach and boards without asking for water there. |
| Knows no point and does not know the schedule | Stays home. |
| Rides and gets water | Remembers the point it started from, if it asked for water there. A group that walked to a stop only to board remembers no point. |
| Cannot board, or gets no water after the ride | Knows no point. |

A share of the groups (`schedule_reach`) knows the bus schedule. This share is drawn
separately from `information_reach`. In S3, informed groups check the working points first and
use the bus when they have no working point in reach or find no water.

### Assumptions to keep in mind

- Walking and bus rides take no model time.
- Walking distance is a straight line from home. The extra walk from an empty point to a bus
  stop is not counted.
- Unmet water does not carry over to the next step.
- Known issue: for the same seed, S1 and S3 do not inform exactly the same groups (about 88%
  overlap), and S2 and S3 do not give the schedule to the same groups. The bus manager and
  these draws share one random-number generator.

## 3. Architecture of the codebase

| Folder | File | What it is | What it calls or reads | Why |
|---|---|---|---|---|
| Start | `run_model.ipynb` | The notebook. You set every setting and run the four scenarios here. | `model/model.py` | To compare the scenarios over five seeds. |
| `model/` | `model.py` | `WaterAccessModel`: the settings, the set-up in `__init__` and `step()`. | `model_functions.py`, `agents.py`, `engine/infrastructure.py` | To build the model and run the agents' rules in a fixed order in every step. |
| `model/` | `model_functions.py` | The set-up steps and calculations. | `agents.py`, `engine/infrastructure.py` | To check the settings, create the groups, link their contacts, choose who is informed and record the results. |
| `model/` | `agents.py` | The agent classes `ResidentGroup`, `Municipality` and `BusManager` and their attributes. | `agent_functions.py` | Each rule method hands the work to a function there. |
| `model/` | `agent_functions.py` | The agent rules, including information and bus rules. | `model.py`, `engine/infrastructure.py` | To decide what each agent does in a step. |
| `model/` | `plots.py` | The supplied figures of a finished run. The notebook does not use them. | `model.py`, `engine/infrastructure.py` | To draw maps, time series and comparisons if needed. |
| `engine/` | `infrastructure.py` | The water system, available as `water_model.infrastructure`. | `network_data.py`, `damage_and_repair.py`, `water_points.py`, `hydraulics.py`, `distances.py` | So the model has one place to ask for water supply, distances, repairs and new points. |
| `engine/` | `network_data.py` | Loads the map. | `networks/<map>/water.inp`, `networks/<map>/resident_units.csv`, `networks/<map>/info.json` | To read the pipes, the residents per junction and the data sources. |
| `engine/` | `damage_and_repair.py` | Breaks and repairs pipes. | None | To set the damage and the repair schedule. |
| `engine/` | `water_points.py` | Places the public water points. | None | To choose the junctions for the points in each district. |
| `engine/` | `hydraulics.py` | Calculates the water flow with EPANET, through WNTR. | None | To find how much water each home and point receives. |
| `engine/` | `distances.py` | Measures walking distances. | None | To find which points each home can reach. |
| `networks/` | `turin_2x2/`, `turin_4x4/`, `turin_6x6/`, `turin_full/` | One folder per map: `water.inp` (the pipes), `resident_units.csv` (the residents per junction), `districts.csv` and `info.json` (the map size and data sources). See [Map sizes](#map-sizes). | None | The input data of the model. |
| `tests/` | `test_model.py` | Checks of the base model. | `model/model.py` | To show that the base model still works after a change. |
| `tests/` | `test_scenarios.py` | Checks of the information and bus rules. | `model/` | To show that the scenarios follow their rules. |
| `tests/` | `settings_for_tests.py` | The settings the tests start from. | `model/model.py` | The model has no default settings except the profiles. |

### The hydraulic simulation runs in the background

The hydraulic simulation is already built for you. It uses WNTR, a Python package for
hydraulic simulation of water networks, and runs from `engine/infrastructure.py`. The model
runs it once at set-up. It runs again in every step in which a scheduled repair finishes,
and each time an agent calls `repair_pipe` or `open_water_point`.

## 4. How to read and change the codebase

Read the files in this order.

| Order | File | Do we modify it? |
|---|---|---|
| 1 | `run_model.ipynb` | Yes: the settings and experiments. |
| 2 | `model/model.py` | Yes. Read `step()` first. |
| 3 | `model/agents.py` | Yes, to add attributes or agent types. |
| 4 | `model/agent_functions.py` | Yes. The behaviour rules are here. |
| 5 | `model/model_functions.py` | Yes, to change set-up or what Mesa records. |
| 6 | `tests/test_scenarios.py` | Yes. Add a test for every rule you change. |
| 7 | `engine/` | No. |

### Order within one step

1. Each water point receives its water for the step.
2. The municipality records which points work. In the first step of a day, the bus manager
   chooses the stops.
3. Informed groups pick the nearest working point in reach.
4. Every group decides where to go.
5. Groups collect water in a random order.
6. The buses run.
7. At the end of each day, groups learn from their contacts.
8. The results are recorded and scheduled repairs are applied.

### Where to start a change

| What you want to change | Where to start |
|---|---|
| The map, step length, shares, bus settings or manager weights | The settings cell in `run_model.ipynb` |
| How groups are created | `create_groups` in `model/model_functions.py` |
| How a group chooses a point | `choose_water_point` in `model/agent_functions.py` |
| What happens when a point is crowded | `collect_water` in `model/agent_functions.py` |
| What informed groups do | `receive_information` in `model/agent_functions.py` |
| How the manager chooses stops | `score_stations` and `choose_stations` in `model/agent_functions.py` |
| Boarding and riding | `run_bus` and `ride_bus` in `model/agent_functions.py` |
| What contacts share | `learn_from_contacts` in `model/agent_functions.py` |
| The social network | `link_social_network` in `model/model_functions.py` |
| What Mesa records | `set_up_data_collection` in `model/model_functions.py` |

### Check your changes

Run the tests from `Base_model/` after every change:

```bash
python -m pytest tests -q
```

### Mesa tools used in the code

Every line that uses one of these Mesa tools has a comment starting with `Mesa:`. The
[Mesa AgentSet documentation](https://mesa.readthedocs.io/stable/apis/agentset.html)
explains the agent-set tools.

| Mesa tool | What it does | Where |
|---|---|---|
| `Model` | Provides the base class for a simulation, with its agents, clock and random numbers. | `model.py` |
| `CellAgent` | Defines an agent that occupies a cell and can move between cells. | `agents.py`, `ResidentGroup` |
| `Agent` | Defines an agent without a position in a space. | `agents.py`, `Municipality` and `BusManager` |
| `move_to(cell)` | Moves an agent to another cell. | `agent_functions.py` |
| `Network` | Defines a space with one cell per water-network node. | `model.py`, set-up 3 |
| `super().__init__(model)` | Adds a new agent to the model and assigns its number, `unique_id`. | `agents.py` |
| `self.cell` | Refers to the cell occupied by the agent. Set it to place the agent. | `agents.py` |
| `self.model` | Gives an agent access to the shared model. | `agent_functions.py`, written as `group.model` |
| `agents_by_type[...]` | Contains all agents of one type. | `model.py` |
| `do("rule")` | Runs the rule once for each agent in the set. | `model.py`, `step()` |
| `shuffle_do("rule")` | Runs the rule once for each agent in the set, in a new random order each step. | `model.py`, `step()` |
| `agg("attribute", sum)` | Sums one attribute across all agents in the set. | `model.py`, `step()` |
| `rng=` | Sets the seed for the model's random numbers. | `model.py`, notebook run cell |
| `self.random` | Provides the seeded random-number generator shared by the model and agents. | `model/` |
| `self.time`, `self.steps`, `self.running` | Track the clock, the step count and the stop signal. | `model.py`, `step()` |
| `DataCollector` | Records selected values, called reporters, in tables when you call `collect()`. | `model_functions.py`, `set_up_data_collection` |
| `get_model_vars_dataframe()` | Returns the recorded results as a pandas table. | notebook run cell |
| `run_for(n)` | Advances the clock by `n` time units and calls `step()` once per unit. | notebook run cell |
| `batch_run` | Runs multiple models with different settings and seeds. | `tests/test_model.py` |

## 5. How to run the model and change settings

| Step | What to do |
|---|---|
| 1 | Use Python 3.12 or newer. From this folder, run `pip install -r requirements.txt`. If you use Jupyter, also run `pip install notebook`. For help with installing, see the [installation guide on Brightspace](https://brightspace.tudelft.nl/d2l/le/lessons/878532/topics/5194004). |
| 2 | Open `run_model.ipynb` in Jupyter or VS Code and select the Python environment in which you installed the packages. |
| 3 | Change the settings cell if needed and run all cells from top to bottom. |

`WaterAccessModel` has **no default settings, except the resident profiles**. Leaving out any
other setting raises a `TypeError`.

| Setting | What it sets | In the notebook |
|---|---|---|
| `network_name` | The map. | `"turin_2x2"` |
| `simulation_days` | Days to simulate. | `3` |
| `time_step_hours` | Hours per step: `1/3`, `1`, `6` or `24`. | `1` |
| `people_per_group` | Target number of residents per group. | `10` |
| `water_need_litres_per_person_per_day` | Water need per person. | `15` |
| `share_information` | Whether groups learn from contacts. | `True` |
| `broken_pipe_fraction` | Share of pipes broken at the start. | `0.4` |
| `recovery_days` | Days until all pipes are repaired (`None` for no repairs). | `30` |
| `water_points_per_district` | Maximum water points per district. | `4` |
| `nominal_point_flow_litres_per_hour` | Flow of a point at full pressure. | `900` |
| `information_reach` | Share of groups informed about working points. | `0.8` |
| `schedule_reach` | Share of groups that know the bus schedule. | `0.8` |
| `stations_per_day` | Water points served by a bus. | `8` |
| `bus_capacity` | People per bus trip. | `50` |
| `bus_trips_per_step` | Trips per step at each served point. | `3` |
| `manager_weights` | Weight of each factor in the manager's score. | all `1.0` |
| `manager_bias` | Strength of the manager's personal preference. | `0.0` |
| `collect_group_data` | Whether to record every group at every step. | `False` |
| `residents_informed`, `bus_active` | The scenario switches. | the `scenarios` dictionary |
| `rng` | The seed. The same seed and settings give the same run. | the `seeds` list, 100 to 104 |
| `profiles` | Share of residents and walking distance per profile. **Optional.** | not set: elderly 25% and 300 m, other 75% and 1,000 m |

The notebook uses `bus_trips_per_step=3` with 1-hour steps, so 3 buses per hour. If you change
the step length, this setting stays "per step".

### Map sizes

Start with `turin_2x2`, and move to a larger map once it works. Changing `network_name` is
enough: the model then reads that map's residents, creates the groups, places the water points
and runs the hydraulic simulation for that map. Larger maps have fewer very small junctions,
so the average group comes closer to `people_per_group`. The run times below are for one
base-model run (20 days, 6-hour steps, seed 42) on an Apple Silicon laptop. Hourly steps and
buses take longer, and the notebook does 20 runs.

| Map | Size | Junctions | Pipes | Districts | Residents | Resident groups | Water points | Run time |
|---|---|---|---|---|---|---|---|---|
| `turin_2x2` | 2 × 2 km | 1,134 | 1,596 | 4 | 26,115 | 3,402 | 16 | about 5 s |
| `turin_4x4` | 4 × 4 km | 3,472 | 4,897 | 16 | 104,446 | 12,913 | 64 | about 16 s |
| `turin_6x6` | 6 × 6 km | 6,268 | 8,684 | 35 | 235,021 | 27,182 | 140 | about 33 s |
| `turin_full` | 14 × 14 km | 14,996 | 19,659 | 127 | 849,118 | 92,469 | 476 | about 75 s |

### Understand the results

The notebook shows one graph and one table. **Every number is the mean of 5 runs with
different seeds.**

| Result | What it measures |
|---|---|
| Graph | Water need met (%) over time per scenario, for elderly and other residents. |
| `Water need met, all (%)` | Share of the required **water volume** received at home or at a point, averaged over all steps. It is not the share of households whose full need was met. |
| `Water need met, elderly (%)`, `other (%)` | The same measure per profile. |
| `Total unmet water (1000 litres)` | Water still missing, added over all steps. The main result. |

The model also records `Groups without a point (%)`, `Broken pipes` and, with buses,
`Bus riders (groups)`, `Bus passengers (people)` and
`Water collected by bus riders (litres)`.
