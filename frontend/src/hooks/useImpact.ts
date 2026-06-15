import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useSeasonType } from '@/context/SeasonTypeContext'

export function useImpactLeaderboard(
  sortBy: 'net' | 'offense' | 'defense' = 'net',
  season?: string,
  limit = 50
) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['impact-leaderboard', sortBy, season, limit, seasonType],
    queryFn: () => api.impact.leaderboard(season, sortBy, limit, seasonType),
  })
}

export function useImpactPlayers(season?: string, limit = 100, offset = 0) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['impact-players', season, limit, offset, seasonType],
    queryFn: () => api.impact.list(season, limit, offset, seasonType),
  })
}

export function usePlayerImpact(playerId: number, season?: string) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['player-impact', playerId, season, seasonType],
    queryFn: () => api.impact.get(playerId, season, seasonType),
    enabled: !!playerId,
  })
}
