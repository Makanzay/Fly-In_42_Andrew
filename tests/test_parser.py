"""Unit tests for the Fly-in parser."""

from __future__ import annotations

import pytest

from flyin.parser import MapParser, ParseError


def test_parser_accepts_valid_map() -> None:
    """A minimal valid map should parse successfully."""
    graph = MapParser().parse_lines(
        [
            "nb_drones: 2",
            "start_hub: start 0 0",
            "end_hub: end 1 0",
            "connection: start-end",
        ]
    )

    assert graph.nb_drones == 2
    assert graph.start_name == "start"
    assert graph.end_name == "end"


def test_parser_rejects_duplicate_connection() -> None:
    """Duplicate undirected links must be rejected."""
    with pytest.raises(ParseError):
        MapParser().parse_lines(
            [
                "nb_drones: 1",
                "start_hub: start 0 0",
                "end_hub: end 1 0",
                "connection: start-end",
                "connection: end-start",
            ]
        )
