"""Player tracking (touches, hustle, speed/distance, catch-shoot, drive, etc)."""

from __future__ import annotations

import logging
from decimal import Decimal

from app.core.season_type import SeasonType, normalise, to_nba_api_form
from app.services import nba_data as _nd
from app.services.nba.models import PlayerTrackingData
from app.services.nba.utils import prefer_season_total_rows
from app.services.redis_cache import CacheKeyPrefix

logger = logging.getLogger(__name__)


class TrackingMixin:
    """Touches, hustle, and per-action tracking fetchers."""

    def get_touch_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get touch tracking stats for all players.

        Returns: touches, front_court_touches, time_of_possession,
                 avg_sec_per_touch, avg_drib_per_touch, pts_per_touch
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_TOUCH_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for touch stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for touch stats (season: %s, season_type: %s), fetching from API",
            season,
            st.value,
        )
        touches = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="Totals",
            player_or_team="Player",
            pt_measure_type="Possessions",
        )
        result = touches.get_normalized_dict()["LeagueDashPtStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_hustle_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get hustle stats for all players.

        Returns: deflections, contested_shots, charges_drawn,
                 loose_balls_recovered, box_outs
        """
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_HUSTLE_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for hustle stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for hustle stats (season: %s, season_type: %s), fetching from API",
            season,
            st.value,
        )
        hustle = self._request_with_retry(
            _nd.LeagueHustleStatsPlayer,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_time="Totals",
        )
        result = hustle.get_normalized_dict()["HustleStatsPlayer"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def fetch_all_tracking_data(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> dict[int, PlayerTrackingData]:
        """Fetch and combine all tracking data for all players."""
        st = normalise(season_type)
        logger.info(
            "Fetching tracking data for season %s (%s)...", season, st.value
        )
        print(f"Fetching tracking data for season {season} ({st.value})...")

        logger.info("Fetching traditional stats...")
        print("  - Fetching traditional stats...")
        traditional = prefer_season_total_rows(self.get_traditional_stats(season, st))

        logger.info("Fetching touch stats...")
        print("  - Fetching touch stats...")
        touches = prefer_season_total_rows(self.get_touch_stats(season, st))

        logger.info("Fetching hustle stats...")
        print("  - Fetching hustle stats...")
        hustle = prefer_season_total_rows(self.get_hustle_stats(season, st))

        combined: dict[int, PlayerTrackingData] = {}

        for player_id, trad in traditional.items():
            touch = touches.get(player_id, {})
            hust = hustle.get(player_id, {})

            if not touch.get("TOUCHES"):
                continue

            combined[player_id] = PlayerTrackingData(
                player_id=player_id,
                player_name=trad.get("PLAYER_NAME", ""),
                team_abbreviation=trad.get("TEAM_ABBREVIATION", ""),
                games_played=trad.get("GP", 0) or 0,
                touches=touch.get("TOUCHES", 0) or 0,
                front_court_touches=touch.get("FRONT_CT_TOUCHES", 0) or 0,
                paint_touches=touch.get("PAINT_TOUCHES", 0) or 0,
                post_touches=touch.get("POST_TOUCHES", 0) or 0,
                elbow_touches=touch.get("ELBOW_TOUCHES", 0) or 0,
                time_of_possession=Decimal(str(touch.get("TIME_OF_POSS", 0) or 0)),
                avg_seconds_per_touch=Decimal(
                    str(touch.get("AVG_SEC_PER_TOUCH", 0) or 0)
                ),
                avg_dribbles_per_touch=Decimal(
                    str(touch.get("AVG_DRIB_PER_TOUCH", 0) or 0)
                ),
                points_per_touch=Decimal(str(touch.get("PTS_PER_TOUCH", 0) or 0)),
                deflections=hust.get("DEFLECTIONS", 0) or 0,
                contested_shots_2pt=hust.get("CONTESTED_SHOTS_2PT", 0) or 0,
                contested_shots_3pt=hust.get("CONTESTED_SHOTS_3PT", 0) or 0,
                charges_drawn=hust.get("CHARGES_DRAWN", 0) or 0,
                loose_balls_recovered=hust.get("LOOSE_BALLS_RECOVERED", 0) or 0,
                off_loose_balls_recovered=hust.get("OFF_LOOSE_BALLS_RECOVERED", 0) or 0,
                def_loose_balls_recovered=hust.get("DEF_LOOSE_BALLS_RECOVERED", 0) or 0,
                pct_loose_balls_off=Decimal(
                    str(hust.get("PCT_LOOSE_BALLS_RECOVERED_OFF", 0) or 0)
                ),
                pct_loose_balls_def=Decimal(
                    str(hust.get("PCT_LOOSE_BALLS_RECOVERED_DEF", 0) or 0)
                ),
                box_outs=hust.get("BOX_OUTS", 0) or 0,
                box_outs_off=hust.get("OFF_BOXOUTS", 0) or 0,
                box_outs_def=hust.get("DEF_BOXOUTS", 0) or 0,
                box_out_player_team_rebs=hust.get("BOX_OUT_PLAYER_TEAM_REBS", 0) or 0,
                box_out_player_rebs=hust.get("BOX_OUT_PLAYER_REBS", 0) or 0,
                pct_box_outs_off=Decimal(str(hust.get("PCT_BOX_OUTS_OFF", 0) or 0)),
                pct_box_outs_def=Decimal(str(hust.get("PCT_BOX_OUTS_DEF", 0) or 0)),
                pct_box_outs_team_reb=Decimal(
                    str(hust.get("PCT_BOX_OUTS_TEAM_REB", 0) or 0)
                ),
                pct_box_outs_reb=Decimal(str(hust.get("PCT_BOX_OUTS_REB", 0) or 0)),
                screen_assists=hust.get("SCREEN_ASSISTS", 0) or 0,
                screen_assist_pts=hust.get("SCREEN_AST_PTS", 0) or 0,
                points=trad.get("PTS", 0) or 0,
                assists=trad.get("AST", 0) or 0,
                turnovers=trad.get("TOV", 0) or 0,
                fta=trad.get("FTA", 0) or 0,
                ftm=trad.get("FTM", 0) or 0,
                minutes=Decimal(str(trad.get("MIN", 0) or 0)),
                plus_minus=trad.get("PLUS_MINUS", 0) or 0,
                steals=trad.get("STL", 0) or 0,
                blocks=trad.get("BLK", 0) or 0,
                offensive_rebounds=trad.get("OREB", 0) or 0,
                defensive_rebounds=trad.get("DREB", 0) or 0,
                rebounds=trad.get("REB", 0) or 0,
                fgm=trad.get("FGM", 0) or 0,
                fga=trad.get("FGA", 0) or 0,
                fg3m=trad.get("FG3M", 0) or 0,
                fg3a=trad.get("FG3A", 0) or 0,
                personal_fouls=trad.get("PF", 0) or 0,
            )

        logger.info("Combined data for %d players", len(combined))
        print(f"  - Combined data for {len(combined)} players")
        return combined

    def get_elbow_touch_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get elbow touch tracking stats for all players."""
        return self._get_pt_measure_stats(
            "ElbowTouch", CacheKeyPrefix.NBA_ELBOW_TOUCH, season, season_type
        )

    def get_post_touch_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get post touch tracking stats for all players."""
        return self._get_pt_measure_stats(
            "PostTouch", CacheKeyPrefix.NBA_POST_TOUCH, season, season_type
        )

    def get_paint_touch_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get paint touch tracking stats for all players."""
        return self._get_pt_measure_stats(
            "PaintTouch", CacheKeyPrefix.NBA_PAINT_TOUCH, season, season_type
        )

    def _get_simple_pt_measure(
        self,
        measure_type: str,
        cache_subkey: str,
        season: str,
        season_type: SeasonType | str,
    ) -> list[dict]:
        """Shared helper for the misc per-measure pt stats with a custom cache shape."""
        st = normalise(season_type)
        cache_key = (
            f"{CacheKeyPrefix.NBA_TRACKING_DATA.value}:{cache_subkey}:{season}:{st.value}"
        )
        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                return cached

        stats = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            pt_measure_type=measure_type,
            per_mode_simple="PerGame",
            player_or_team="Player",
        )
        result = stats.get_normalized_dict()["LeagueDashPtStats"]
        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_speed_distance_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get speed and distance tracking stats for all players (per game)."""
        return self._get_simple_pt_measure(
            "SpeedDistance", "speed_distance", season, season_type
        )

    def get_passing_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get passing tracking stats for all players (per game)."""
        return self._get_simple_pt_measure("Passing", "passing", season, season_type)

    def get_rebounding_tracking_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get rebounding tracking stats for all players (per game)."""
        return self._get_simple_pt_measure(
            "Rebounding", "rebounding", season, season_type
        )

    def get_catch_shoot_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get catch-and-shoot tracking stats for all players."""
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_CATCH_SHOOT_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for catch-shoot stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for catch-shoot stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        stats = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="PerGame",
            player_or_team="Player",
            pt_measure_type="CatchShoot",
        )
        result = stats.get_normalized_dict()["LeagueDashPtStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_pullup_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get pull-up shooting tracking stats for all players."""
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_PULLUP_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for pull-up stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for pull-up stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        stats = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="PerGame",
            player_or_team="Player",
            pt_measure_type="PullUpShot",
        )
        result = stats.get_normalized_dict()["LeagueDashPtStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_drive_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get drive tracking stats for all players."""
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_DRIVE_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for drive stats (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for drive stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        stats = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="PerGame",
            player_or_team="Player",
            pt_measure_type="Drives",
        )
        result = stats.get_normalized_dict()["LeagueDashPtStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result

    def get_efficiency_tracking_stats(
        self,
        season: str = "2024-25",
        season_type: SeasonType | str = SeasonType.REGULAR_SEASON,
    ) -> list[dict]:
        """Get efficiency tracking stats (assisted/unassisted FG breakdown)."""
        st = normalise(season_type)
        cache_key = self._get_cache_key(CacheKeyPrefix.NBA_EFFICIENCY_STATS, season, st)

        if not self.bypass_cache:
            cached = _nd.redis_cache.get(cache_key)
            if cached is not None:
                logger.info(
                    "Cache hit for efficiency tracking stats"
                    " (season: %s, season_type: %s)",
                    season,
                    st.value,
                )
                return cached

        logger.info(
            "Cache miss for efficiency tracking stats (season: %s, season_type: %s),"
            " fetching from API",
            season,
            st.value,
        )
        efficiency = self._request_with_retry(
            _nd.LeagueDashPtStats,
            season=season,
            season_type_all_star=to_nba_api_form(st),
            per_mode_simple="PerGame",
            player_or_team="Player",
            pt_measure_type="Efficiency",
        )
        result = efficiency.get_normalized_dict()["LeagueDashPtStats"]

        _nd.redis_cache.set(cache_key, result, ttl=_nd.settings.cache_ttl_tracking_stats)
        return result
