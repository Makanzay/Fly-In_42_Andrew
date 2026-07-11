"""Terminal visual helpers for the Fly-in simulation."""

from __future__ import annotations

from typing import Dict

from flyin.models import Graph, Path


class TerminalVisualizer:
    """Adds optional ANSI color and human-readable summaries."""

    _ANSI: Dict[str, str] = {
        "black": "\033[30m",
        "red": "\033[31m",
        "green": "\033[32m",
        "yellow": "\033[33m",
        "blue": "\033[34m",
        "magenta": "\033[35m",
        "cyan": "\033[36m",
        "white": "\033[37m",
        "gray": "\033[90m",
        "grey": "\033[90m",
    }
    _RESET = "\033[0m"

    def __init__(self, enabled: bool = True, quiet: bool = False) -> None:
        """Configure terminal display behavior."""
        self.enabled = enabled
        self.quiet = quiet

    def zone_name(self, graph: Graph, zone_name: str) -> str:
        """Return a possibly colored zone name."""
        if not self.enabled:
            return zone_name
        color = graph.zone(zone_name).color.lower()
        prefix = self._ANSI.get(color)
        if prefix is None:
            return zone_name
        return f"{prefix}{zone_name}{self._RESET}"

    def movement(self, graph: Graph, drone_id: int, destination: str) -> str:
        """Return one formatted movement token."""
        return f"D{drone_id}-{self.zone_name(graph, destination)}"

    def raw_movement(self, drone_id: int, destination: str) -> str:
        """Return a movement token that must not be colorized."""
        return f"D{drone_id}-{destination}"

    def summary(
        self,
        graph: Graph,
        paths: list[Path],
        result: "SimulationResult",
    ) -> str:
        """Return a compact explanation of the simulation result."""
        best = paths[0]
        return (
            f"Drones delivered: {graph.nb_drones}\n"
            f"Turns used: {result.turn_count}\n"
            f"Candidate paths cached: {len(paths)}\n"
            f"Best path cost: {best.cost}\n"
            f"Best path: {' -> '.join(best.zones)}"
        )


from flyin.simulator import SimulationResult  # noqa: E402
