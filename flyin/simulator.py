"""Turn-based movement scheduler for drones."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Counter as CounterType, Dict, Optional, Set, Tuple

from flyin.models import Drone, Graph, Path, ZoneType


class SimulationError(RuntimeError):
    """Raised when a valid simulation cannot be produced."""


@dataclass(frozen=True)
class SimulationResult:
    """Result returned by the simulator."""

    turn_lines: list[str]
    turn_count: int


@dataclass(frozen=True)
class _Move:
    """A planned one-turn drone action."""

    drone: Drone
    source: str
    destination: str
    connection_name: str
    travel_cost: int


class Simulator:
    """Greedy turn scheduler respecting zone and connection capacities."""

    def __init__(
        self,
        graph: Graph,
        paths: list[Path],
        visualizer: "TerminalVisualizer",
    ) -> None:
        """Prepare the simulation state."""
        if not paths:
            raise SimulationError("no available path")
        self._graph = graph
        self._paths = paths
        self._visualizer = visualizer
        self._drones = [
            Drone(identifier=index, zone_name=graph.start_name)
            for index in range(1, graph.nb_drones + 1)
        ]
        self._path_loads: CounterType[Path] = Counter()
        self._assigned_path_loads: CounterType[Path] = Counter()
        self._path_capacities = self._compute_path_capacities()
        self._remaining_costs = self._compute_remaining_costs()

    def run(self) -> SimulationResult:
        """Run the simulation until every drone reaches the end zone."""
        lines: list[str] = []
        safety_limit = max(
            1000,
            self._graph.nb_drones * len(self._graph.zones) * 20,
        )

        while not self._all_delivered():
            if len(lines) > safety_limit:
                raise SimulationError("simulation exceeded safety limit")
            tokens = self._advance_one_turn()
            if tokens:
                lines.append(" ".join(tokens))
            else:
                raise SimulationError("deadlock detected: no drone moved")
        return SimulationResult(turn_lines=lines, turn_count=len(lines))

    def _advance_one_turn(self) -> list[str]:
        """Advance all drones by one simulation turn."""
        tokens = self._complete_restricted_transits()
        moves = self._plan_zone_moves()
        for move in moves:
            tokens.append(self._apply_move(move))
        return tokens

    def _complete_restricted_transits(self) -> list[str]:
        """Move drones that spent the previous turn on a restricted edge."""
        tokens: list[str] = []
        for drone in self._drones:
            if drone.delivered or drone.in_transit_to is None:
                continue
            drone.remaining_turns -= 1
            if drone.remaining_turns > 0:
                connection_name = drone.in_transit_connection or ""
                tokens.append(
                    self._visualizer.raw_movement(
                        drone.identifier,
                        connection_name,
                    )
                )
                continue
            destination = drone.in_transit_to
            drone.in_transit_to = None
            drone.in_transit_connection = None
            drone.zone_name = destination
            if destination == self._graph.end_name:
                drone.delivered = True
            tokens.append(
                self._visualizer.movement(
                    self._graph,
                    drone.identifier,
                    destination,
                )
            )
        return tokens

    def _plan_zone_moves(self) -> list[_Move]:
        """Plan simultaneous moves for drones currently in zones."""
        candidates = self._movable_drones()
        candidates.sort(key=self._drone_priority)
        occupancy = self._zone_occupancy()
        departures: CounterType[str] = Counter()
        arrivals: CounterType[str] = Counter()
        link_usage: CounterType[Tuple[str, str]] = Counter()
        planned: list[_Move] = []
        moving_drone_ids: Set[int] = set()

        for drone in candidates:
            if drone.identifier in moving_drone_ids:
                continue
            move = self._best_available_move(
                drone,
                occupancy,
                departures,
                arrivals,
                link_usage,
            )
            if move is None:
                continue
            planned.append(move)
            moving_drone_ids.add(drone.identifier)
            departures[move.source] += 1
            arrivals[move.destination] += 1
            key = self._connection_key(move.source, move.destination)
            link_usage[key] += 1
        return planned

    def _movable_drones(self) -> list[Drone]:
        """Return drones able to choose a zone move this turn."""
        return [
            drone
            for drone in self._drones
            if not drone.delivered and drone.in_transit_to is None
        ]

    def _drone_priority(self, drone: Drone) -> Tuple[int, int]:
        """Sort front drones first so they free capacity for others."""
        if drone.path is None:
            return (10**8, drone.identifier)
        try:
            index = drone.path.index_of(drone.zone_name)
        except ValueError:
            return (10**8, drone.identifier)
        remaining = len(drone.path.zones) - index
        return (remaining, drone.identifier)

    def _best_available_move(
        self,
        drone: Drone,
        occupancy: CounterType[str],
        departures: CounterType[str],
        arrivals: CounterType[str],
        link_usage: CounterType[Tuple[str, str]],
    ) -> Optional[_Move]:
        """Choose the best valid move for one drone."""
        for path in self._path_options_for(drone):
            next_zone = path.next_after(drone.zone_name)
            if next_zone is None:
                continue
            move = self._build_move(drone, path, next_zone)
            if self._move_is_available(
                move,
                occupancy,
                departures,
                arrivals,
                link_usage,
            ):
                if drone.path is None:
                    self._assigned_path_loads[path] += 1
                drone.path = path
                return move
        return None

    def _path_options_for(self, drone: Drone) -> list[Path]:
        """Return path choices valid from the drone current zone."""
        options = [
            path
            for path in self._paths
            if drone.zone_name in path.zones
            and path.zones[-1] == self._graph.end_name
        ]
        options.sort(key=lambda path: self._path_score(path, drone.zone_name))
        return options

    def _path_score(self, path: Path, zone_name: str) -> Tuple[int, int, int]:
        """Score paths to spread drones over high-throughput routes."""
        load = self._assigned_path_loads[path]
        capacity = self._path_capacities[path]
        pipeline_delay = load // capacity
        remaining = self._remaining_costs.get((path, zone_name), path.cost)
        return (remaining + pipeline_delay, path.cost, -path.priority_count)

    def _build_move(self, drone: Drone, path: Path, next_zone: str) -> _Move:
        """Create a move object for a path step."""
        connection = self._graph.connection_between(drone.zone_name, next_zone)
        return _Move(
            drone=drone,
            source=drone.zone_name,
            destination=next_zone,
            connection_name=connection.name,
            travel_cost=self._graph.zone(next_zone).movement_cost,
        )

    def _move_is_available(
        self,
        move: _Move,
        occupancy: CounterType[str],
        departures: CounterType[str],
        arrivals: CounterType[str],
        link_usage: CounterType[Tuple[str, str]],
    ) -> bool:
        """Check zone and connection capacity for a planned move."""
        connection = self._graph.connection_between(
            move.source,
            move.destination,
        )
        key = self._connection_key(move.source, move.destination)
        if link_usage[key] >= connection.max_link_capacity:
            return False
        destination_zone = self._graph.zone(move.destination)
        if destination_zone.zone_type == ZoneType.BLOCKED:
            return False
        capacity = destination_zone.capacity
        if capacity is None:
            return True
        occupied_after_departure = (
            occupancy[move.destination]
            - departures[move.destination]
            + arrivals[move.destination]
        )
        return occupied_after_departure < capacity

    def _apply_move(self, move: _Move) -> str:
        """Apply a planned move and return the output token."""
        drone = move.drone
        if move.travel_cost == 2:
            drone.in_transit_to = move.destination
            drone.in_transit_connection = move.connection_name
            drone.remaining_turns = 1
            drone.zone_name = ""
            if drone.path is not None:
                self._path_loads[drone.path] += 1
            return self._visualizer.raw_movement(
                drone.identifier,
                move.connection_name,
            )

        drone.zone_name = move.destination
        if drone.path is not None:
            self._path_loads[drone.path] += 1
        if move.destination == self._graph.end_name:
            drone.delivered = True
        return self._visualizer.movement(
            self._graph,
            drone.identifier,
            move.destination,
        )

    def _zone_occupancy(self) -> CounterType[str]:
        """Count drones currently occupying each zone."""
        occupancy: CounterType[str] = Counter()
        for drone in self._drones:
            if not drone.delivered and drone.in_transit_to is None:
                occupancy[drone.zone_name] += 1
        return occupancy

    def _all_delivered(self) -> bool:
        """Return True when every drone reached the end zone."""
        return all(drone.delivered for drone in self._drones)

    def _connection_key(self, first: str, second: str) -> Tuple[str, str]:
        """Return a normalized connection usage key."""
        key_first, key_second = sorted((first, second))
        return (key_first, key_second)

    def _compute_path_capacities(self) -> Dict[Path, int]:
        """Estimate each path throughput from zones and connections."""
        capacities: Dict[Path, int] = {}
        for path in self._paths:
            bottleneck = self._graph.nb_drones
            for index, zone_name in enumerate(path.zones[1:], start=1):
                previous = path.zones[index - 1]
                connection = self._graph.connection_between(
                    previous,
                    zone_name,
                )
                bottleneck = min(bottleneck, connection.max_link_capacity)
                zone_capacity = self._graph.zone(zone_name).capacity
                if zone_capacity is not None:
                    bottleneck = min(bottleneck, zone_capacity)
            capacities[path] = max(1, bottleneck)
        return capacities

    def _compute_remaining_costs(self) -> Dict[Tuple[Path, str], int]:
        """Cache weighted suffix costs for every zone on every path."""
        costs: Dict[Tuple[Path, str], int] = {}
        for path in self._paths:
            remaining = 0
            costs[(path, path.zones[-1])] = 0
            for index in range(len(path.zones) - 2, -1, -1):
                zone_name = path.zones[index]
                next_zone = path.zones[index + 1]
                remaining += self._graph.zone(next_zone).movement_cost
                costs[(path, zone_name)] = remaining
        return costs


from flyin.visualizer import TerminalVisualizer  # noqa: E402
