"""Season type helpers — Regular Season vs Playoffs.

The NBA stats API distinguishes ``"Regular Season"`` and ``"Playoffs"`` via
its ``season_type_*`` parameters. We expose a normalised wire form
(``"regular_season"`` / ``"playoffs"``) on our HTTP API and in cache keys,
and convert to the NBA API form only at the edge.
"""

from __future__ import annotations

from enum import StrEnum

from fastapi import Query

__all__ = [
    "SeasonType",
    "to_nba_api_form",
    "normalise",
    "DEFAULT_SEASON_TYPE",
    "season_type_query",
]


class SeasonType(StrEnum):
    """Wire-format season type. Values are stable and used in URLs + cache keys."""

    REGULAR_SEASON = "regular_season"
    PLAYOFFS = "playoffs"


DEFAULT_SEASON_TYPE = SeasonType.REGULAR_SEASON

_NBA_API_FORM: dict[SeasonType, str] = {
    SeasonType.REGULAR_SEASON: "Regular Season",
    SeasonType.PLAYOFFS: "Playoffs",
}


def to_nba_api_form(season_type: SeasonType | str) -> str:
    """Convert a SeasonType to the value the NBA stats API expects.

    Accepts either a ``SeasonType`` member or its string value. Raises
    ``ValueError`` for unknown inputs.
    """
    if isinstance(season_type, SeasonType):
        return _NBA_API_FORM[season_type]
    return _NBA_API_FORM[normalise(season_type)]


def season_type_query() -> Query:  # type: ignore[type-arg]
    """FastAPI Query factory for the ``season_type`` URL parameter.

    Use as ``season_type: SeasonType = season_type_query()`` on any route that
    should accept ``?season_type=regular_season`` or ``?season_type=playoffs``.
    Defaults to Regular Season so existing callers keep working unchanged.
    """
    return Query(
        default=DEFAULT_SEASON_TYPE,
        description=(
            "Filter to a specific season type. "
            "Defaults to ``regular_season``. "
            "Note: playoff data may not be populated for every stat surface yet."
        ),
        alias="season_type",
    )


def normalise(value: str | SeasonType | None) -> SeasonType:
    """Coerce free-form input to a SeasonType.

    Accepts ``None`` (returns the default), a SeasonType member, the wire
    form (``"regular_season"``, ``"playoffs"``), or the NBA API form
    (``"Regular Season"``, ``"Playoffs"``). Comparison is case-insensitive
    and tolerant of spaces.
    """
    if value is None:
        return DEFAULT_SEASON_TYPE
    if isinstance(value, SeasonType):
        return value
    canonical = value.strip().lower().replace(" ", "_")
    try:
        return SeasonType(canonical)
    except ValueError as exc:
        raise ValueError(
            f"Unknown season_type {value!r}; expected one of "
            f"{[m.value for m in SeasonType]}"
        ) from exc
