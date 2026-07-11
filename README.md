*This project has been created as part of the 42 curriculum by lmpolo.*

# Fly-in

## Description

Fly-in routes a fleet of drones from one start hub to one end hub through a
network of connected zones. The objective is to deliver every drone in as few
simulation turns as possible while respecting:

- zone capacity limits;
- connection capacity limits;
- blocked zones;
- restricted zones that take two turns to enter;
- priority zones that should be preferred when paths have similar costs.

The project is written in Python 3.10+, uses an object-oriented structure, and
does not rely on graph libraries such as `networkx` or `graphlib`.

## Instructions

Install the development tools:

```sh
make install
```

Run the simulator on the default example map:

```sh
make run
```

Run another map:

```sh
make run MAP=maps/linear.txt
```

Run without ANSI colors and without the summary:

```sh
python3 main.py maps/example.txt --no-color --quiet
```

Run tests and static checks:

```sh
make test
make lint
```

Run the local bonus benchmark set:

```sh
make bonus
```

Clean generated files:

```sh
make clean
```

## Input Format

The first meaningful line defines the number of drones:

```txt
nb_drones: 5
```

Then the map defines exactly one `start_hub`, exactly one `end_hub`, any number
of regular `hub` zones, and bidirectional `connection` lines:

```txt
start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
connection: hub-corridorA [max_link_capacity=2]
```

Comments starting with `#` are ignored. Zone names may not contain spaces or
dashes because dashes are used by the connection syntax.

## Example

Input:

```txt
nb_drones: 2
start_hub: start 0 0
end_hub: end 3 0
hub: a 1 0
hub: b 2 0
connection: start-a
connection: a-b
connection: b-end
```

Expected output shape:

```txt
D1-a
D1-b D2-a
D1-end D2-b
D2-end
```

Each line is one simulation turn. Drones that wait are omitted. A move into a
restricted zone first prints the connection name, then the destination zone on
the following turn.

## Architecture

The code is split into small classes:

- `Zone`, `Connection`, `Graph`, `Path`, and `Drone` in `flyin/models.py`
  represent the domain.
- `MapParser` in `flyin/parser.py` validates the subject format and raises clear
  line-based errors.
- `PathFinder` in `flyin/pathfinder.py` computes candidate routes from start to
  end.
- `Simulator` in `flyin/simulator.py` schedules simultaneous drone movements.
- `TerminalVisualizer` in `flyin/visualizer.py` formats movement tokens and
  optional colored output.

## Algorithm Choices

The solution uses two phases.

First, `PathFinder` enumerates simple candidate paths with a priority queue. The
path score is based on the movement cost of the destination zones:

- normal zone: cost 1;
- priority zone: cost 1 with a small priority bonus;
- restricted zone: cost 2;
- blocked zone: never entered.

The path list is cached, so the simulator does not recompute paths every turn.
For a practical peer-evaluation map, keeping the best 256 paths gives enough
route diversity without exploding memory.

Second, `Simulator` runs a turn-by-turn greedy scheduler. At each turn it:

1. completes drones that were already travelling toward a restricted zone;
2. sorts drones so the ones closest to the end move first;
3. tries to move each drone along its assigned path;
4. assigns new drones at the start across several paths using path cost plus
   current path load and estimated bottleneck capacity;
5. checks zone capacity after planned departures and arrivals;
6. checks connection capacity for all simultaneous moves.

This makes corridors flow correctly: a drone leaving a zone frees capacity for
another drone entering that same turn.

For the bonus optimization, the simulator also caches:

- the remaining weighted cost from each path position to the end;
- the bottleneck capacity of each path, based on zone and link capacities.

This prevents the shortest route from receiving every drone when another route
has better throughput. Drones standing on a shared zone may also choose another
candidate path if that path gives a better score for the remaining trip.

The path search is exponential in the worst case because listing all simple
paths can be exponential in a dense graph. In practice, the `limit` parameter
caps this cost. The simulation loop is approximately `O(T * D * P)` where `T`
is the number of turns, `D` is the number of drones, and `P` is the number of
cached paths considered when assigning a route. Memory usage is mainly the graph
plus the cached path list.

## Bonus Benchmarks

The repository includes local benchmark maps to demonstrate the bonus behavior:

```sh
make bonus
```

Current local results:

```txt
OK   linear.txt                     4 turns / target <= 6
OK   example.txt                    5 turns / target <= 10
OK   bonus_fork_4.txt               4 turns / target <= 8
OK   bonus_capacity_12.txt          4 turns / target <= 12
OK   bonus_challenger_25.txt        4 turns / target <= 45
```

`bonus_challenger_25.txt` is a local challenger-style map with 25 drones. It is
not claimed to be the official hidden map from the subject; it is included to
show that the scheduler can use high-capacity parallel paths efficiently.

## Visual Representation

The mandatory movement output is always printed. When colors are enabled,
destination zone names use ANSI colors from the optional `color=<value>`
metadata. This gives immediate visual feedback about drones entering important
areas such as green start/priority zones, yellow end zones, or red restricted
zones.

The `--quiet` flag prints only the mandatory simulation lines. Without
`--quiet`, the program also prints a short summary with:

- number of delivered drones;
- number of turns;
- number of cached candidate paths;
- best path and its weighted cost.

## Error Handling

The parser stops on invalid input and prints a clear error message. It checks:

- positive drone count;
- unique start and end hubs;
- duplicate zone names;
- unknown zones in connections;
- duplicate undirected connections;
- valid metadata syntax;
- valid zone types;
- positive capacities.

## Resources

- Python documentation: `argparse`, `dataclasses`, `enum`, `heapq`, and
  `collections.Counter`.
- PEP 257 for docstring conventions.
- PEP 484 for type hints.
- The 42 Fly-in subject PDF.

AI was used as an assistant to structure the project, generate a first version
of the implementation, explain the algorithmic choices, and prepare validation
commands. The final code was reviewed through local execution, unit tests,
`flake8`, and `mypy`.
