"""Regression tests for PlayerCardService pipeline refactors.

Covers the season-global cached lookups and the COUNT-based defensive rank
introduced when the card pipeline was de-duplicated (previously this service
had no test coverage at all).
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest

from app.models import Player, PlayerAllInOneMetrics, SeasonStats
from app.services import player_card as player_card_module
from app.services.player_card import PlayerCardService
from app.services.redis_cache import DecimalEncoder

SEASON = "2024-25"


class _FakeCache:
    """In-memory stand-in for redis_cache that round-trips through JSON.

    It mirrors the real service's JSON behaviour (int dict keys come back as
    strings), so these tests catch key-type regressions in the cache helpers
    rather than masking them with a dict that preserves int keys.
    """

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    def get(self, key: str):
        raw = self._store.get(key)
        return None if raw is None else json.loads(raw)

    def set(self, key: str, value, ttl: int | None = None) -> bool:
        self._store[key] = json.dumps(value, cls=DecimalEncoder)
        return True


def _seed(db) -> None:
    # Four players with descending rapm_defense. Player 104 has the best raw
    # value but is below the 500-minute qualifying floor, so it must be
    # excluded from both the defensive ranking and the opponent-tier map.
    rows = [
        (101, "Alpha Stopper", "F", Decimal("4.0"), 1800),
        (102, "Beta Wall", "C", Decimal("2.5"), 1500),
        (103, "Gamma Wing", "G", Decimal("1.0"), 900),
        (104, "Delta Bench", "G", Decimal("9.9"), 200),
    ]
    for pid, name, pos, rapm_def, minutes in rows:
        db.add(Player(id=pid, nba_id=pid, name=name, position=pos, active=True))
        db.add(
            SeasonStats(
                id=pid,
                player_id=pid,
                season=SEASON,
                games_played=60,
                total_minutes=minutes,
            )
        )
        db.add(
            PlayerAllInOneMetrics(
                id=pid,
                player_id=pid,
                season=SEASON,
                rapm_defense=rapm_def,
                epm=rapm_def,
            )
        )


@pytest.fixture()
def patched_cache(monkeypatch):
    """Replace the module-level redis_cache with a JSON-backed fake."""
    fake = _FakeCache()
    monkeypatch.setattr(player_card_module, "redis_cache", fake)
    return fake


def test_defensive_rank_counts_strictly_better_qualifiers(
    seeded_session, patched_cache
):
    session = seeded_session(_seed)
    # 101 is the best qualifier -> rank 1; then 102 -> 2; 103 -> 3.
    assert PlayerCardService(session, 101, SEASON)._compute_defensive_rank() == 1
    assert PlayerCardService(session, 102, SEASON)._compute_defensive_rank() == 2
    assert PlayerCardService(session, 103, SEASON)._compute_defensive_rank() == 3


def test_defensive_rank_excludes_sub_threshold_minutes(
    seeded_session, patched_cache
):
    session = seeded_session(_seed)
    # 104 has the highest rapm_defense but only 200 minutes -> not ranked.
    assert PlayerCardService(session, 104, SEASON)._compute_defensive_rank() is None


def test_position_map_round_trips_int_keys_through_cache(
    seeded_session, patched_cache
):
    session = seeded_session(_seed)
    svc = PlayerCardService(session, 101, SEASON)
    computed = svc._get_player_position_map()  # cache miss -> compute + store
    cached = svc._get_player_position_map()  # cache hit -> JSON round-trip
    assert computed == cached
    assert all(isinstance(k, int) for k in cached)
    assert cached[101] == "F"


def test_opponent_tier_map_round_trips_int_keys_through_cache(
    seeded_session, patched_cache
):
    session = seeded_session(_seed)
    svc = PlayerCardService(session, 101, SEASON)
    computed = svc._get_opponent_tier_map()  # cache miss -> compute + store
    cached = svc._get_opponent_tier_map()  # cache hit -> JSON round-trip
    assert computed == cached
    assert all(isinstance(k, int) for k in cached)
    # Only the three players above the 500-minute floor get a tier.
    assert set(cached) == {101, 102, 103}
