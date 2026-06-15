import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type SeasonType = 'regular_season' | 'playoffs'

const SEASON_TYPES: SeasonType[] = ['regular_season', 'playoffs']
const STORAGE_KEY = 'season_type'
const DEFAULT_SEASON_TYPE: SeasonType = 'regular_season'

interface SeasonTypeContextValue {
  seasonType: SeasonType
  setSeasonType: (s: SeasonType) => void
}

const SeasonTypeContext = createContext<SeasonTypeContextValue>({
  seasonType: DEFAULT_SEASON_TYPE,
  setSeasonType: () => {},
})

function readInitialSeasonType(): SeasonType {
  if (typeof window === 'undefined') return DEFAULT_SEASON_TYPE
  const stored = window.localStorage.getItem(STORAGE_KEY)
  if (stored && (SEASON_TYPES as string[]).includes(stored)) {
    return stored as SeasonType
  }
  return DEFAULT_SEASON_TYPE
}

export function SeasonTypeProvider({ children }: { children: ReactNode }) {
  const [seasonType, setSeasonTypeState] = useState<SeasonType>(readInitialSeasonType)

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, seasonType)
    } catch {
      // Storage may be unavailable (private mode, quota). The toggle still
      // works in-memory for the session — silently ignore.
    }
  }, [seasonType])

  return (
    <SeasonTypeContext.Provider value={{ seasonType, setSeasonType: setSeasonTypeState }}>
      {children}
    </SeasonTypeContext.Provider>
  )
}

export function useSeasonType() {
  return useContext(SeasonTypeContext)
}

export const SEASON_TYPE_LABELS: Record<SeasonType, string> = {
  regular_season: 'Regular Season',
  playoffs: 'Playoffs',
}
