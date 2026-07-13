"""Shared NBA API row-shape helpers used by mixins, scripts, and Celery tasks."""

from __future__ import annotations

from decimal import Decimal


def prefer_season_total_rows(
    rows: list[dict],
    id_key: str = "PLAYER_ID",
) -> dict[int, dict]:
    """Collapse multi-stint NBA API rows, preferring season totals (TOT).

    LeagueDash endpoints return one row per team stint plus often a ``TOT``
    aggregate for traded players. Dict-comprehension by player ID silently
    keeps the last row, which is usually a partial stint.

    Preference order:
      1. TEAM_ABBREVIATION == "TOT" (or TEAM_ID == 0)
      2. Otherwise the row with the most games played
      3. Otherwise the first-seen row
    """
    by_id: dict[int, dict] = {}
    for row in rows:
        pid = row.get(id_key)
        if pid is None:
            continue
        pid = int(pid)
        existing = by_id.get(pid)
        if existing is None:
            by_id[pid] = row
            continue

        team = str(row.get("TEAM_ABBREVIATION") or "")
        team_id = row.get("TEAM_ID")
        is_tot = team == "TOT" or team_id in (0, "0")
        existing_team = str(existing.get("TEAM_ABBREVIATION") or "")
        existing_team_id = existing.get("TEAM_ID")
        existing_is_tot = existing_team == "TOT" or existing_team_id in (0, "0")

        if is_tot and not existing_is_tot:
            by_id[pid] = row
        elif not is_tot and not existing_is_tot:
            if (row.get("GP") or 0) > (existing.get("GP") or 0):
                by_id[pid] = row
    return by_id


def flatten_shot_location_rows(shot_data: list[dict]) -> list[dict]:
    """Flatten LeagueDashPlayerShotLocations MultiIndex rows into per-zone records.

    The NBA API returns nested/tuple column headers like
    ``('Restricted Area', 'FGM')``. Both the fetch script and Celery refresh
    must use this same flatten path.
    """
    if not shot_data:
        return []
    if not any(isinstance(k, tuple) for k in shot_data[0].keys()):
        return shot_data

    flat_records: list[dict] = []
    for row in shot_data:
        player_id = None
        for key, val in row.items():
            if isinstance(key, tuple):
                if key[1] == "PLAYER_ID" or str(key[1]) == "PLAYER_ID":
                    player_id = val
                    break
            elif key == "PLAYER_ID":
                player_id = val
                break
        if not player_id:
            continue

        zones: dict[str, dict] = {}
        total_fga = Decimal(0)
        for key, val in row.items():
            if not isinstance(key, tuple) or len(key) != 2:
                continue
            zone_name, stat_name = str(key[0]), str(key[1])
            if not zone_name:
                continue
            if zone_name not in zones:
                zones[zone_name] = {"PLAYER_ID": player_id, "ZONE_NAME": zone_name}
            zones[zone_name][stat_name] = val
            if stat_name == "FGA" and val is not None:
                total_fga += Decimal(str(val))

        for zone_dict in zones.values():
            zone_dict["TOTAL_FGA"] = total_fga
            flat_records.append(zone_dict)
    return flat_records
