"""Path search algorithms for Fly-in."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Tuple

from flyin.models import Graph, Path, ZoneType


@dataclass(order=True)
class _QueueItem:
    """Internal priority queue item for path enumeration."""

    score: int
    cost: int
    priority_penalty: int
    zones: Tuple[str, ...] = field(compare=False)


class PathFinder:
    """Find useful start-to-end paths without external graph libraries."""

    def __init__(self, graph: Graph) -> None:
        """Store graph and path cache."""
        self._graph = graph
        self._cache: list[Path] | None = None

    def find_paths(self, limit: int = 96) -> list[Path]:
        """Return candidate paths sorted by cost and priority preference."""
        if self._cache is not None:
            return self._cache[:limit]
        paths: list[Path] = []
        queue: list[_QueueItem] = []
        start = self._graph.start_name
        heapq.heappush(queue, _QueueItem(0, 0, 0, (start,)))
        max_depth = max(1, len(self._graph.zones))

        while queue and len(paths) < limit:
            item = heapq.heappop(queue)
            current = item.zones[-1]
            if current == self._graph.end_name:
                paths.append(
                    Path(
                        zones=item.zones,
                        cost=item.cost,
                        priority_count=-item.priority_penalty,
                    )
                )
                continue
            if len(item.zones) > max_depth:
                continue

            for neighbor in self._graph.neighbors(current):
                if neighbor in item.zones:
                    continue
                zone = self._graph.zone(neighbor)
                if zone.zone_type == ZoneType.BLOCKED:
                    continue
                cost = item.cost + zone.movement_cost
                priority_penalty = item.priority_penalty
                if zone.zone_type == ZoneType.PRIORITY:
                    priority_penalty -= 1
                score = cost * 10 + priority_penalty
                heapq.heappush(
                    queue,
                    _QueueItem(
                        score=score,
                        cost=cost,
                        priority_penalty=priority_penalty,
                        zones=(*item.zones, neighbor),
                    ),
                )

        if not paths:
            raise ValueError("no route from start_hub to end_hub")
        paths.sort(key=lambda path: (path.cost, -path.priority_count))
        self._cache = paths
        return paths[:limit]
