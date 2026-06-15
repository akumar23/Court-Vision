import type { GameLog, ImpactLeaderboardEntry, Player, PlayerCardOption, PlayerDetail, PlayerImpact, PlayerPerGameStats } from '@/types'
import type { PlayTypeKey, PlayTypeLeaderboardResponse, PlayTypeSortBy, PlayerPlayTypeStats } from '@/types/playType'
import type { PlayerCardData } from '@/types/playerCard'
import type { SeasonType } from '@/context/SeasonTypeContext'

const API_BASE = '/api'

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`)
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}

/**
 * Build a query string from a set of typed parameters, omitting any that
 * are ``undefined`` / ``null`` / empty. Centralises ``season_type`` plumbing
 * so each method below stays readable.
 */
function qs(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue
    sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  seasons: {
    list: () => fetchJson<string[]>('/players/seasons'),
  },
  players: {
    list: (params?: { season?: string; position?: string; team?: string; seasonType?: SeasonType }) =>
      fetchJson<Player[]>(
        `/players${qs({
          season: params?.season,
          position: params?.position,
          team: params?.team,
          season_type: params?.seasonType,
        })}`,
      ),
    available: () => fetchJson<PlayerCardOption[]>('/players/available'),
    get: (id: number, season?: string, seasonType?: SeasonType) =>
      fetchJson<PlayerDetail>(`/players/${id}${qs({ season, season_type: seasonType })}`),
    card: (id: number, season?: string, seasonType?: SeasonType) =>
      fetchJson<PlayerCardData>(`/players/${id}/card${qs({ season, season_type: seasonType })}`),
    gameLogs: (id: number, season?: string, seasonType?: SeasonType) =>
      fetchJson<GameLog[]>(`/players/${id}/games${qs({ season, season_type: seasonType })}`),
  },
  leaderboards: {
    offensive: (season?: string, limit = 50, seasonType?: SeasonType) =>
      fetchJson<Player[]>(
        `/leaderboards/offensive${qs({ limit, season, season_type: seasonType })}`,
      ),
    defensive: (season?: string, limit = 50, seasonType?: SeasonType) =>
      fetchJson<Player[]>(
        `/leaderboards/defensive${qs({ limit, season, season_type: seasonType })}`,
      ),
    overall: (season?: string, limit = 50, seasonType?: SeasonType) =>
      fetchJson<Player[]>(
        `/leaderboards/overall${qs({ limit, season, season_type: seasonType })}`,
      ),
    perGame: (sortBy: string, season?: string, limit = 10, seasonType?: SeasonType) =>
      fetchJson<PlayerPerGameStats[]>(
        `/leaderboards/per-game${qs({ sort_by: sortBy, limit, season, season_type: seasonType })}`,
      ),
    seasons: () => fetchJson<{ season: string }[]>('/leaderboards/seasons'),
  },
  impact: {
    leaderboard: (
      season?: string,
      sortBy: 'net' | 'offense' | 'defense' = 'net',
      limit = 50,
      seasonType?: SeasonType,
    ) =>
      fetchJson<ImpactLeaderboardEntry[]>(
        `/impact/leaderboard${qs({ limit, sort_by: sortBy, season, season_type: seasonType })}`,
      ),
    list: (season?: string, limit = 100, offset = 0, seasonType?: SeasonType) =>
      fetchJson<PlayerImpact[]>(
        `/impact/players${qs({ limit, offset, season, season_type: seasonType })}`,
      ),
    get: (playerId: number, season?: string, seasonType?: SeasonType) =>
      fetchJson<PlayerImpact>(
        `/impact/players/${playerId}${qs({ season, season_type: seasonType })}`,
      ),
  },
  playTypes: {
    leaderboard: (
      playType: PlayTypeKey = 'isolation',
      sortBy: PlayTypeSortBy = 'ppp',
      season?: string,
      limit = 50,
      minPoss = 50,
      seasonType?: SeasonType,
    ) =>
      fetchJson<PlayTypeLeaderboardResponse>(
        `/play-types/leaderboard${qs({
          play_type: playType,
          sort_by: sortBy,
          limit,
          min_poss: minPoss,
          season,
          season_type: seasonType,
        })}`,
      ),
    list: (season?: string, limit = 50, offset = 0, seasonType?: SeasonType) =>
      fetchJson<PlayerPlayTypeStats[]>(
        `/play-types/players${qs({ limit, offset, season, season_type: seasonType })}`,
      ),
    get: (playerId: number, season?: string, seasonType?: SeasonType) =>
      fetchJson<PlayerPlayTypeStats>(
        `/play-types/players/${playerId}${qs({ season, season_type: seasonType })}`,
      ),
  },
}
