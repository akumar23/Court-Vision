"""Defensive tracking (contested shots, rim/zone defense, matchups, synergy)."""

from __future__ import annotations

import logging
from typing import Any

from app.core.season_type import SeasonType, normalise, to_nba_api_form
from app.services import nba_data as _nd
from app.services.redis_cache import CacheKeyPrefix

logger = logging.getLogger(__name__)


class DefenseMixin:
    """Defensive tracking, zone defense, defender-distance, and matchup fetchers."""

    def get_defensive_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get defensive tracking stats for all players.

        Returns: dfg%, contested_2pt, contested_3pt
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_DEFENSIVE_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for defensive stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for defensive stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        defense = self._request_with_retry(
            _nd.LeagueDashPtDefend,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="Totals",
            defense_category="Overall",
        )
        result = defense.get_normalized_dict()["LeagueDashPTDefend"]

        # Cache the result
        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def _get_pt_defend_stats(
        self,
        cache_prefix: CacheKeyPrefix,
        defense_category: str,
        label: str,
        season: str,
        season_type: SeasonType | str,
    ) -> list[dict]:
        """Shared fetcher for LeagueDashPtDefend variants.

        Each ``defense_category`` (Overall, Less Than 6Ft, 3 Pointers, …) gets its
        own cache key prefix. Centralising the cache + retry boilerplate keeps the
        per-zone helpers below thin and consistent.
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(cache_prefix, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for %s (season: %s, season_type: %s)",
                    label,
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for %s (season: %s, season_type: %s), fetching from API",
            label,
            season,
            st.value,
        )
        stats = self._request_with_retry(
            _nd.LeagueDashPtDefend,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="Totals",
            defense_category=defense_category,
        )
        result = stats.get_normalized_dict()["LeagueDashPTDefend"]
        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_rim_protection_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get rim protection stats (shots within 6 feet of the basket)."""
        return self._get_pt_defend_stats(
            CacheKeyPrefix.NBA_RIM_PROTECTION,
            "Less Than 6Ft",
            "rim protection stats",
            season,
            season_type,
        )

    def get_three_point_defense_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get 3-point defense stats (3-point shots contested per player)."""
        return self._get_pt_defend_stats(
            CacheKeyPrefix.NBA_DEFENSE_3PT,
            "3 Pointers",
            "3PT defense stats",
            season,
            season_type,
        )

    def get_two_point_defense_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get 2-point defense stats (2-point shots contested per player)."""
        return self._get_pt_defend_stats(
            CacheKeyPrefix.NBA_DEFENSE_2PT,
            "2 Pointers",
            "2PT defense stats",
            season,
            season_type,
        )

    def get_long_midrange_defense_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get long-midrange (>15 ft) defense stats for all players."""
        return self._get_pt_defend_stats(
            CacheKeyPrefix.NBA_DEFENSE_LONG_MID,
            "Greater Than 15Ft",
            "long-mid defense stats",
            season,
            season_type,
        )

    def get_less_than_10ft_defense_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get <10 ft defense stats for all players (near-rim + short paint)."""
        return self._get_pt_defend_stats(
            CacheKeyPrefix.NBA_DEFENSE_LT_10FT,
            "Less Than 10Ft",
            "<10ft defense stats",
            season,
            season_type,
        )

    def get_defender_distance_shooting(
        self,
        season: str = "2024-25",
        distance_range: str = "",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get shooting stats filtered by closest defender distance.

        Args:
            season: NBA season string
            distance_range: One of "0-2 Feet - Very Tight", "2-4 Feet - Tight",
                          "4-6 Feet - Open", "6+ Feet - Wide Open", or "" for overall
            season_type: SeasonType or string ("regular_season"/"playoffs").
        """
        st = normalise(season_type)
        cache_key = (
            f"{CacheKeyPrefix.NBA_TRACKING_DATA.value}:def_dist:"
            f"{distance_range}:{season}:{st.value}"
        )
        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                return cached

        stats = self._request_with_retry(
            _nd.LeagueDashPlayerPtShot,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="PerGame",
            close_def_dist_range_nullable=distance_range,
        )
        result = stats.get_normalized_dict()["LeagueDashPTShots"]
        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_defensive_synergy_stats(
        self,
        play_type: str,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get defensive Synergy play type stats for all players.

        Args:
            play_type: Play type name (e.g., "Isolation", "PRBallHandler")
            season: NBA season string
            season_type: SeasonType or string ("regular_season"/"playoffs").
        """
        st = normalise(season_type)
        cache_key = (
            f"{CacheKeyPrefix.NBA_PLAY_TYPE_STATS.value}:def:{play_type}:{season}"
            f":{st.value}"
        )
        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                return cached

        synergy = self._request_with_retry(
            _nd.SynergyPlayTypes,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            play_type_nullable=play_type,
            player_or_team_abbreviation="P",
            type_grouping_nullable="defensive",
        )
        result = synergy.get_normalized_dict().get("SynergyPlayType", [])
        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_matchup_stats(
        self,
        season: str = "2024-25",
        def_player_id: int | None = None,
        off_player_id: int | None = None,
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get player-vs-player matchup data from LeagueSeasonMatchups.

        Can filter by defender or offensive player. If neither is specified,
        returns all matchups (very large dataset).

        Args:
            season: NBA season string (e.g., "2024-25")
            def_player_id: Filter by defender NBA player ID
            off_player_id: Filter by offensive player NBA player ID
            season_type: SeasonType or string ("regular_season"/"playoffs").

        Returns:
            List of matchup dictionaries with per-matchup shooting stats

        Raises:
            CircuitBreakerError: If circuit breaker is open
            RateLimitError: If rate limited after max retries
        """
        st = normalise(season_type)
        suffix = f"{season}:{st.value}"
        if def_player_id:
            suffix += f":def_{def_player_id}"
        if off_player_id:
            suffix += f":off_{off_player_id}"
        cache_key = f"{CacheKeyPrefix.NBA_MATCHUP_STATS.value}:{suffix}"

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info("Cache hit for matchup stats (%s)", suffix)
                return cached

        logger.info(
            "Cache miss for matchup stats (%s), fetching from API", suffix
        )

        # NBA's LeagueSeasonMatchups uses ``season_type_playoffs`` as the
        # parameter name; the value still takes "Regular Season"/"Playoffs".
        kwargs: dict[str, Any] = {
            "season": season,
            "per_mode_simple": "Totals",
            "season_type_playoffs": to_nba_api_form(st),
        }
        if def_player_id:
            kwargs["def_player_id_nullable"] = def_player_id
        if off_player_id:
            kwargs["off_player_id_nullable"] = off_player_id

        matchups = self._request_with_retry(_nd.LeagueSeasonMatchups, **kwargs)
        result = matchups.get_normalized_dict()["SeasonMatchups"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_all_matchup_stats(
        self,
        season: str = "2024-25",
        player_ids: list[int] | None = None,
        progress_callback: callable | None = None,
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> dict[int, list[dict]]:
        """Fetch defensive matchup data for multiple players.

        For each player, fetches their top matchups as a defender.

        Args:
            season: NBA season string (e.g., "2024-25")
            player_ids: List of NBA player IDs to fetch matchups for.
                If None, fetches for all players (expensive).
            progress_callback: Optional callback(current, total, player_name)

        Returns:
            Dict keyed by defender player_id with list of matchup dicts
        """
        result: dict[int, list[dict]] = {}

        if player_ids is None:
            logger.warning("No player_ids provided, skipping matchup fetch")
            return result

        for idx, player_id in enumerate(player_ids):
            if progress_callback:
                progress_callback(idx + 1, len(player_ids), str(player_id))

            try:
                matchups = self.get_matchup_stats(
                    season=season,
                    def_player_id=player_id,
                    season_type=season_type,
                )
                # Sort by partial possessions descending to get top matchups
                matchups.sort(
                    key=lambda m: m.get("PARTIAL_POSS", 0) or 0, reverse=True
                )
                result[player_id] = matchups
            except Exception as e:
                logger.warning(
                    "Failed to fetch matchups for player %d: %s", player_id, e
                )
                continue

        logger.info("Fetched matchup data for %d players", len(result))
        return result
