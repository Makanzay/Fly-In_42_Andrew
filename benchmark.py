"""Small benchmark runner for the local Fly-in maps."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from flyin.parser import MapParser
from flyin.pathfinder import PathFinder
from flyin.simulator import Simulator
from flyin.visualizer import TerminalVisualizer


@dataclass(frozen=True)
class BenchmarkCase:
    """One benchmark map and its expected maximum turn count."""

    path: Path
    target_turns: int


class BenchmarkRunner:
    """Run maps and compare their score to local bonus targets."""

    def __init__(self, cases: list[BenchmarkCase]) -> None:
        """Store benchmark cases."""
        self._cases = cases

    def run(self) -> int:
        """Execute every benchmark and return a shell status code."""
        failures = 0
        for case in self._cases:
            turns = self._simulate(case.path)
            status = "OK" if turns <= case.target_turns else "MISS"
            if status == "MISS":
                failures += 1
            print(
                f"{status:4} {case.path.name:28} "
                f"{turns:3} turns / target <= {case.target_turns}"
            )
        return 1 if failures else 0

    def _simulate(self, map_path: Path) -> int:
        """Return the number of turns needed for one map."""
        graph = MapParser().parse_file(str(map_path))
        paths = PathFinder(graph).find_paths(limit=256)
        visualizer = TerminalVisualizer(enabled=False, quiet=True)
        result = Simulator(graph, paths, visualizer).run()
        return result.turn_count


def main() -> int:
    """Run the built-in local benchmark set."""
    cases = [
        BenchmarkCase(Path("maps/linear.txt"), 6),
        BenchmarkCase(Path("maps/example.txt"), 10),
        BenchmarkCase(Path("maps/bonus_fork_4.txt"), 8),
        BenchmarkCase(Path("maps/bonus_capacity_12.txt"), 12),
        BenchmarkCase(Path("maps/bonus_challenger_25.txt"), 45),
    ]
    return BenchmarkRunner(cases).run()


if __name__ == "__main__":
    raise SystemExit(main())
