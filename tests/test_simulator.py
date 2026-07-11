"""Unit tests for the Fly-in simulator."""

from __future__ import annotations

from flyin.parser import MapParser
from flyin.pathfinder import PathFinder
from flyin.simulator import Simulator
from flyin.visualizer import TerminalVisualizer


def test_linear_map_completes_all_drones() -> None:
    """Two drones should finish a simple capacity-one corridor."""
    graph = MapParser().parse_lines(
        [
            "nb_drones: 2",
            "start_hub: start 0 0",
            "end_hub: end 3 0",
            "hub: a 1 0",
            "hub: b 2 0",
            "connection: start-a",
            "connection: a-b",
            "connection: b-end",
        ]
    )
    paths = PathFinder(graph).find_paths()
    result = Simulator(graph, paths, TerminalVisualizer(False, True)).run()

    assert result.turn_lines[-1] == "D2-end"
    assert result.turn_count <= 4
