"""Shot-location and league-wide shot-average fetchers."""

from __future__ import annotations

import logging

from app.core.season_type import SeasonType, normalise, to_nba_api_form
from app.services import nba_data as _nd
from app.services.redis_cache import CacheKeyPrefix

logger = logging.getLogger(__name__)


class ShotsMixin:
    """Shot location and league-wide shot average fetchers."""

    def get_shot_location_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get shot location stats (by zone) for all players.

        Returns per-zone FGM, FGA, FG_PCT for: Restricted Area, In The Paint
        (Non-RA), Mid-Range, Left Corner 3, Right Corner 3, Above the Break 3,
        Backcourt.
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_SHOT_LOCATIONS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for shot location stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for shot location stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        shots = self._request_with_retry(
            _nd.LeagueDashPlayerShotLocations,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            distance_range="By Zone",
            per_mode_detailed="PerGame",
        )
        # get_normalized_dict() fails when the API returns nested column headers
        # (unhashable type: 'dict'). Use get_data_frames() which is more robust.
        try:
            dfs = shots.get_data_frames()
            result = dfs[0].to_dict("records") if dfs else []
        except Exception:
            result = shots.get_normalized_dict().get("ShotLocations", [])

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_league_shot_averages(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get league-wide average FG% by shot zone."""
        st = normalise(season_type)
        cache_key = self._get_cache_key(
            CacheKeyPrefix.NBA_LEAGUE_SHOT_AVERAGES, season, st
        )

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for league shot averages (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for league shot averages (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        averages = self._request_with_retry(
            _nd.ShotChartLeagueWide,
            season=season,
            season_type_all_star=to_nba_api_form(st),
        )
        result = averages.get_normalized_dict().get("LeagueWide", [])

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result
