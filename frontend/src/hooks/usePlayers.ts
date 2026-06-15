import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useSeasonType } from '@/context/SeasonTypeContext'

export function usePlayers(params?: { season?: string; position?: string; team?: string }) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['players', params, seasonType],
    queryFn: () => api.players.list({ ...params, seasonType }),
  })
}

export function usePlayer(id: number, season?: string) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['player', id, season, seasonType],
    queryFn: () => api.players.get(id, season, seasonType),
    enabled: !!id,
  })
}

export function useLeaderboard(type: 'offensive' | 'defensive' | 'overall', season?: string) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['leaderboard', type, season, seasonType],
    queryFn: () => api.leaderboards[type](season, undefined, seasonType),
  })
}

export function usePerGameLeaderboard(sortBy: string, season?: string, limit = 10) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['leaderboard', 'per-game', sortBy, season, seasonType],
    queryFn: () => api.leaderboards.perGame(sortBy, season, limit, seasonType),
  })
}

export function useLeaderboardSeasons() {
  return useQuery({
    queryKey: ['leaderboard', 'seasons'],
    queryFn: () => api.leaderboards.seasons(),
  })
}
