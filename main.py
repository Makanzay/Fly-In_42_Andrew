"""Command line entry point for the Fly-in project."""

from __future__ import annotations

import argparse
import sys

from flyin.parser import MapParser, ParseError
from flyin.pathfinder import PathFinder
from flyin.simulator import SimulationError, Simulator
from flyin.visualizer import TerminalVisualizer


def build_argument_parser() -> argparse.ArgumentParser:
    """Create the command line argument parser."""
    parser = argparse.ArgumentParser(
        description="Route drones through a constrained zone graph."
    )
    parser.add_argument("map_file", help="Path to the map file to simulate.")
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored terminal output.",
    )
    parser.add_argument(
        "--paths",
        type=int,
        default=256,
        help="Maximum number of candidate paths to keep.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Only print mandatory simulation movement lines.",
    )
    return parser


def main() -> int:
    """Run parsing, pathfinding, and simulation."""
    args = build_argument_parser().parse_args()
    try:
        graph = MapParser().parse_file(args.map_file)
        paths = PathFinder(graph).find_paths(args.paths)
        visualizer = TerminalVisualizer(
            enabled=not args.no_color,
            quiet=args.quiet,
        )
        result = Simulator(graph, paths, visualizer).run()
    except (OSError, ParseError, SimulationError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for line in result.turn_lines:
        print(line)
    if not args.quiet:
        print()
        print(visualizer.summary(graph, paths, result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
