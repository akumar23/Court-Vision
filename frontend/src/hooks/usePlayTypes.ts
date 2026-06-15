import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useSeasonType } from '@/context/SeasonTypeContext'
import type { PlayTypeKey, PlayTypeSortBy } from '@/types/playType'

export function usePlayTypeLeaderboard(
  playType: PlayTypeKey = 'isolation',
  sortBy: PlayTypeSortBy = 'ppp',
  season?: string,
  limit = 50,
  minPoss = 50
) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['play-type-leaderboard', playType, sortBy, season, limit, minPoss, seasonType],
    queryFn: () => api.playTypes.leaderboard(playType, sortBy, season, limit, minPoss, seasonType),
  })
}

export function usePlayTypePlayers(season?: string, limit = 50, offset = 0) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['play-type-players', season, limit, offset, seasonType],
    queryFn: () => api.playTypes.list(season, limit, offset, seasonType),
  })
}

export function usePlayerPlayTypes(playerId: number, season?: string) {
  const { seasonType } = useSeasonType()
  return useQuery({
    queryKey: ['player-play-types', playerId, season, seasonType],
    queryFn: () => api.playTypes.get(playerId, season, seasonType),
    enabled: !!playerId,
  })
}
