"""Advanced and clutch stat fetchers."""

from __future__ import annotations

import logging

from app.core.season_type import SeasonType, normalise, to_nba_api_form
from app.services import nba_data as _nd
from app.services.redis_cache import CacheKeyPrefix

logger = logging.getLogger(__name__)


class AdvancedMixin:
    """Advanced (pace/ratings/PIE) and clutch-time stat fetchers."""

    def get_advanced_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get advanced stats for all players.

        Returns: TS%, USG%, ORtg, DRtg, PACE, PIE, EFG%, AST%, AST_TO,
                 AST_RATIO, OREB%, DREB%, REB%, TM_TOV%
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_ADVANCED_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for advanced stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for advanced stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        stats = self._request_with_retry(
            _nd.LeagueDashPlayerStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_detailed="PerGame",
            measure_type_detailed_defense="Advanced",
        )
        result = stats.get_normalized_dict()["LeagueDashPlayerStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_clutch_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get clutch time stats for all players.

        Clutch is defined as the last 5 minutes of a game when the score
        differential is 5 points or fewer.
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_CLUTCH_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for clutch stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for clutch stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        clutch = self._request_with_retry(
            _nd.LeagueDashPlayerClutch,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            ahead_behind="Ahead or Behind",
            clutch_time="Last 5 Minutes",
            point_diff=5,
            per_mode_detailed="PerGame",
            measure_type_detailed_defense="Base",
        )
        result = clutch.get_normalized_dict().get("LeagueDashPlayerClutch", [])

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result
