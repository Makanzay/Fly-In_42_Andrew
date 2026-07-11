"""Core domain models for zones, connections, paths, and drones."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class ZoneType(str, Enum):
    """Known zone types from the subject."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"


@dataclass(frozen=True)
class Zone:
    """A named place in the map."""

    name: str
    x: int
    y: int
    zone_type: ZoneType = ZoneType.NORMAL
    color: str = "none"
    max_drones: int = 1
    is_start: bool = False
    is_end: bool = False

    @property
    def capacity(self) -> Optional[int]:
        """Return None for unlimited zones, otherwise the maximum occupancy."""
        if self.is_start or self.is_end:
            return None
        return self.max_drones

    @property
    def movement_cost(self) -> int:
        """Return the number of turns needed to enter this zone."""
        if self.zone_type == ZoneType.RESTRICTED:
            return 2
        return 1


@dataclass(frozen=True)
class Connection:
    """A bidirectional edge between two zones."""

    first: str
    second: str
    max_link_capacity: int = 1

    @property
    def key(self) -> Tuple[str, str]:
        """Return a normalized key used to detect duplicates."""
        first, second = sorted((self.first, self.second))
        return (first, second)

    @property
    def name(self) -> str:
        """Return the display name used for in-flight restricted moves."""
        return f"{self.first}-{self.second}"

    def other(self, zone_name: str) -> str:
        """Return the zone at the other side of this connection."""
        if zone_name == self.first:
            return self.second
        return self.first


@dataclass
class Graph:
    """Object-oriented graph representation without graph libraries."""

    nb_drones: int
    zones: Dict[str, Zone] = field(default_factory=dict)
    connections: Dict[Tuple[str, str], Connection] = field(
        default_factory=dict,
    )
    adjacency: Dict[str, List[Connection]] = field(default_factory=dict)
    start_name: str = ""
    end_name: str = ""

    def add_zone(self, zone: Zone) -> None:
        """Add a zone to the graph."""
        self.zones[zone.name] = zone
        self.adjacency[zone.name] = []
        if zone.is_start:
            self.start_name = zone.name
        if zone.is_end:
            self.end_name = zone.name

    def add_connection(self, connection: Connection) -> None:
        """Add a bidirectional connection to the graph."""
        self.connections[connection.key] = connection
        self.adjacency[connection.first].append(connection)
        self.adjacency[connection.second].append(connection)

    def zone(self, name: str) -> Zone:
        """Return a zone by name."""
        return self.zones[name]

    def connection_between(self, first: str, second: str) -> Connection:
        """Return the connection between two zones."""
        key_first, key_second = sorted((first, second))
        key = (key_first, key_second)
        return self.connections[key]

    def neighbors(self, zone_name: str) -> List[str]:
        """Return accessible neighbor names for a zone."""
        names: List[str] = []
        for connection in self.adjacency[zone_name]:
            other = connection.other(zone_name)
            if self.zones[other].zone_type != ZoneType.BLOCKED:
                names.append(other)
        return names


@dataclass(frozen=True)
class Path:
    """A candidate route from start to end."""

    zones: Tuple[str, ...]
    cost: int
    priority_count: int

    def index_of(self, zone_name: str) -> int:
        """Return the index of a zone in the path."""
        return self.zones.index(zone_name)

    def next_after(self, zone_name: str) -> Optional[str]:
        """Return the next zone on this path, if any."""
        index = self.index_of(zone_name)
        if index + 1 >= len(self.zones):
            return None
        return self.zones[index + 1]


@dataclass
class Drone:
    """Mutable simulation state for one drone."""

    identifier: int
    zone_name: str
    path: Optional[Path] = None
    delivered: bool = False
    in_transit_to: Optional[str] = None
    in_transit_connection: Optional[str] = None
    remaining_turns: int = 0
