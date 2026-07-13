"""Regression tests for the stat-accuracy audit fixes."""

from decimal import Decimal
from types import SimpleNamespace

from app.services.bpm_calculator import CLOCK_MINUTES_PER_GAME, BPMCalculator
from app.services.metrics import apply_metric_percentiles_and_overall
from app.services.metrics_utils import assign_percentiles
from app.services.nba.utils import flatten_shot_location_rows, prefer_season_total_rows


class TestVORPDenominator:
    def test_clock_minutes_is_48(self):
        assert CLOCK_MINUTES_PER_GAME == Decimal("48")

    def test_vorp_uses_48_minute_game(self):
        calc = BPMCalculator()
        # BPM = 0 → VORP = (0 - (-2)) * (2400 / (48*82)) * (82/82) = 2 * (2400/3936)
        vorp = calc._calculate_vorp(
            bpm=Decimal("0"),
            minutes=Decimal("2400"),
            games_played=82,
        )
        expected = Decimal("2") * (Decimal("2400") / (Decimal("48") * Decimal("82")))
        assert abs(vorp - expected) < Decimal("0.0001")
        # Old 240-minute denominator understated VORP by ~5×
        old_wrong = Decimal("2") * (Decimal("2400") / (Decimal("240") * Decimal("82")))
        assert vorp > old_wrong * Decimal("4")


class TestPreferSeasonTotalRows:
    def test_prefers_tot_over_stint(self):
        rows = [
            {"PLAYER_ID": 1, "TEAM_ABBREVIATION": "BOS", "GP": 40, "PTS": 800},
            {"PLAYER_ID": 1, "TEAM_ABBREVIATION": "TOT", "GP": 70, "PTS": 1400},
            {"PLAYER_ID": 1, "TEAM_ABBREVIATION": "LAL", "GP": 30, "PTS": 600},
        ]
        by_id = prefer_season_total_rows(rows)
        assert by_id[1]["TEAM_ABBREVIATION"] == "TOT"
        assert by_id[1]["PTS"] == 1400

    def test_falls_back_to_most_games_without_tot(self):
        rows = [
            {"PLAYER_ID": 2, "TEAM_ABBREVIATION": "NYK", "GP": 20, "PTS": 200},
            {"PLAYER_ID": 2, "TEAM_ABBREVIATION": "MIA", "GP": 45, "PTS": 900},
        ]
        by_id = prefer_season_total_rows(rows)
        assert by_id[2]["TEAM_ABBREVIATION"] == "MIA"


class TestFlattenShotLocations:
    def test_flattens_multiindex_rows(self):
        row = {
            ("", "PLAYER_ID"): 99,
            ("Restricted Area", "FGM"): 10,
            ("Restricted Area", "FGA"): 15,
            ("Corner 3", "FGM"): 2,
            ("Corner 3", "FGA"): 8,
        }
        flat = flatten_shot_location_rows([row])
        assert len(flat) == 2
        zones = {r["ZONE_NAME"] for r in flat}
        assert zones == {"Restricted Area", "Corner 3"}
        assert all(r["TOTAL_FGA"] == Decimal("23") for r in flat)


class TestAssignPercentiles:
    def test_ties_share_percentile(self):
        result = assign_percentiles([10.0, 20.0, 20.0, 30.0], higher_is_better=True)
        assert result[1] == result[2]
        assert result[0] < result[1] < result[3]


class TestOverallMetricScale:
    def test_overall_blends_percentiles_not_raw_metrics(self):
        # Defense raw scores are ~10× offense; blending raw would make overall
        # track defense almost exclusively.
        stats = [
            SimpleNamespace(
                offensive_metric=Decimal("5"),
                defensive_metric=Decimal("50"),
                offensive_percentile=None,
                defensive_percentile=None,
                overall_metric=None,
            ),
            SimpleNamespace(
                offensive_metric=Decimal("10"),
                defensive_metric=Decimal("10"),
                offensive_percentile=None,
                defensive_percentile=None,
                overall_metric=None,
            ),
            SimpleNamespace(
                offensive_metric=Decimal("1"),
                defensive_metric=Decimal("100"),
                offensive_percentile=None,
                defensive_percentile=None,
                overall_metric=None,
            ),
        ]
        apply_metric_percentiles_and_overall(stats)
        # Player 1: best offense, mid defense → competitive overall
        # Player 2: mid offense, worst defense
        # Player 3: worst offense, best defense
        assert stats[0].overall_metric is not None
        assert stats[1].overall_metric is not None
        assert stats[2].overall_metric is not None
        # Best pure defender should not automatically crush best scorer
        # once we blend percentiles (0.6 off / 0.4 def).
        assert float(stats[0].overall_metric) > float(stats[2].overall_metric) * 0.7
