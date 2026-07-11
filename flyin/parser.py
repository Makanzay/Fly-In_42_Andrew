"""Parser for the Fly-in map format."""

from __future__ import annotations

import re
from typing import Dict, Iterable, Tuple

from flyin.models import Connection, Graph, Zone, ZoneType


class ParseError(ValueError):
    """Raised when the map file does not respect the expected syntax."""


class MapParser:
    """Parse a map file into a validated Graph object."""

    _ZONE_RE = re.compile(
        r"^(start_hub|end_hub|hub):\s+"
        r"([^\s-]+)\s+(-?\d+)\s+(-?\d+)\s*(\[[^\]]*\])?\s*$"
    )
    _CONNECTION_RE = re.compile(
        r"^connection:\s+([^\s-]+)-([^\s-]+)\s*(\[[^\]]*\])?\s*$"
    )

    def parse_file(self, path: str) -> Graph:
        """Parse a map file from disk."""
        with open(path, "r", encoding="utf-8") as file_obj:
            return self.parse_lines(file_obj.readlines())

    def parse_lines(self, lines: Iterable[str]) -> Graph:
        """Parse map lines and return a graph."""
        meaningful = self._strip_comments(lines)
        if not meaningful:
            raise ParseError("line 1: empty map")
        line_number, first_line = meaningful[0]
        nb_drones = self._parse_nb_drones(line_number, first_line)
        graph = Graph(nb_drones=nb_drones)
        seen_start = False
        seen_end = False

        for current_line, text in meaningful[1:]:
            zone_match = self._ZONE_RE.match(text)
            connection_match = self._CONNECTION_RE.match(text)
            if zone_match:
                kind, name, x_text, y_text, metadata_text = zone_match.groups()
                if graph.connections:
                    raise ParseError(
                        f"line {current_line}: zones must be defined "
                        "before connections"
                    )
                if name in graph.zones:
                    raise ParseError(
                        f"line {current_line}: duplicate zone '{name}'"
                    )
                metadata = self._parse_metadata(current_line, metadata_text)
                zone = self._build_zone(
                    current_line,
                    kind,
                    name,
                    x_text,
                    y_text,
                    metadata,
                )
                if zone.is_start and seen_start:
                    raise ParseError(
                        f"line {current_line}: duplicate start_hub"
                    )
                if zone.is_end and seen_end:
                    raise ParseError(f"line {current_line}: duplicate end_hub")
                seen_start = seen_start or zone.is_start
                seen_end = seen_end or zone.is_end
                graph.add_zone(zone)
            elif connection_match:
                first, second, metadata_text = connection_match.groups()
                metadata = self._parse_metadata(current_line, metadata_text)
                connection = self._build_connection(
                    current_line,
                    first,
                    second,
                    metadata,
                    graph,
                )
                graph.add_connection(connection)
            else:
                raise ParseError(f"line {current_line}: invalid syntax")

        if not seen_start:
            raise ParseError("missing start_hub")
        if not seen_end:
            raise ParseError("missing end_hub")
        if not graph.connections:
            raise ParseError("missing connections")
        return graph

    def _strip_comments(
        self,
        lines: Iterable[str],
    ) -> list[Tuple[int, str]]:
        """Remove comments and blank lines while keeping line numbers."""
        meaningful: list[Tuple[int, str]] = []
        for index, raw_line in enumerate(lines, start=1):
            text = raw_line.split("#", 1)[0].strip()
            if text:
                meaningful.append((index, text))
        return meaningful

    def _parse_nb_drones(self, line_number: int, text: str) -> int:
        """Parse the first line containing the drone count."""
        match = re.match(r"^nb_drones:\s+(\d+)\s*$", text)
        if not match:
            raise ParseError(
                f"line {line_number}: first line must be nb_drones: "
                "<positive_integer>"
            )
        value = int(match.group(1))
        if value <= 0:
            raise ParseError(f"line {line_number}: nb_drones must be positive")
        return value

    def _parse_metadata(
        self,
        line_number: int,
        metadata_text: str | None,
    ) -> Dict[str, str]:
        """Parse optional bracketed key=value metadata."""
        metadata: Dict[str, str] = {}
        if metadata_text is None:
            return metadata
        inner = metadata_text[1:-1].strip()
        if not inner:
            return metadata
        for item in inner.split():
            if "=" not in item:
                raise ParseError(
                    f"line {line_number}: invalid metadata item '{item}'"
                )
            key, value = item.split("=", 1)
            if not key or not value:
                raise ParseError(
                    f"line {line_number}: invalid metadata item '{item}'"
                )
            if key in metadata:
                raise ParseError(
                    f"line {line_number}: duplicate metadata key '{key}'"
                )
            metadata[key] = value
        return metadata

    def _build_zone(
        self,
        line_number: int,
        kind: str,
        name: str,
        x_text: str,
        y_text: str,
        metadata: Dict[str, str],
    ) -> Zone:
        """Build and validate a Zone instance."""
        allowed = {"zone", "color", "max_drones"}
        self._reject_unknown_metadata(line_number, metadata, allowed)
        zone_type = self._parse_zone_type(line_number, metadata.get("zone"))
        max_drones = self._parse_positive_int(
            line_number,
            metadata.get("max_drones", "1"),
            "max_drones",
        )
        return Zone(
            name=name,
            x=int(x_text),
            y=int(y_text),
            zone_type=zone_type,
            color=metadata.get("color", "none"),
            max_drones=max_drones,
            is_start=kind == "start_hub",
            is_end=kind == "end_hub",
        )

    def _build_connection(
        self,
        line_number: int,
        first: str,
        second: str,
        metadata: Dict[str, str],
        graph: Graph,
    ) -> Connection:
        """Build and validate a Connection instance."""
        self._reject_unknown_metadata(
            line_number,
            metadata,
            {"max_link_capacity"},
        )
        if first == second:
            raise ParseError(f"line {line_number}: self connection forbidden")
        if first not in graph.zones or second not in graph.zones:
            raise ParseError(
                f"line {line_number}: connection references unknown zone"
            )
        connection = Connection(
            first=first,
            second=second,
            max_link_capacity=self._parse_positive_int(
                line_number,
                metadata.get("max_link_capacity", "1"),
                "max_link_capacity",
            ),
        )
        if connection.key in graph.connections:
            raise ParseError(f"line {line_number}: duplicate connection")
        return connection

    def _reject_unknown_metadata(
        self,
        line_number: int,
        metadata: Dict[str, str],
        allowed: set[str],
    ) -> None:
        """Reject metadata keys not defined by the subject."""
        for key in metadata:
            if key not in allowed:
                raise ParseError(
                    f"line {line_number}: unknown metadata key '{key}'"
                )

    def _parse_zone_type(
        self,
        line_number: int,
        value: str | None,
    ) -> ZoneType:
        """Parse and validate a zone type."""
        if value is None:
            return ZoneType.NORMAL
        try:
            return ZoneType(value)
        except ValueError as exc:
            raise ParseError(
                f"line {line_number}: invalid zone type '{value}'"
            ) from exc

    def _parse_positive_int(
        self,
        line_number: int,
        value: str,
        field_name: str,
    ) -> int:
        """Parse a positive integer metadata value."""
        if not value.isdigit() or int(value) <= 0:
            raise ParseError(
                f"line {line_number}: {field_name} must be positive"
            )
        return int(value)
