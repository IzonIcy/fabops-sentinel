'use client'

import { useState, useEffect, useCallback } from 'react'

interface UseApiResult<T> {
  data: T | null
  error: Error | null
  loading: boolean
  refetch: () => void
}

// Fetches data and owns the request state. Pass intervalMs to poll. The next
// request is scheduled only after the previous one settles, so a slow response
// never overlaps the next tick, and a poll does not clear the screen it is
// refreshing. A change to deps is a different record, so it does clear.
export function useApi<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  deps: unknown[] = [],
  intervalMs?: number,
): UseApiResult<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [loading, setLoading] = useState(true)
  const [trigger, setTrigger] = useState(0)

  const depsKey = JSON.stringify(deps)

  const refetch = useCallback(() => {
    setTrigger((n) => n + 1)
  }, [])

  // Runs before the fetch effect below, on mount and whenever the record under
  // review changes, so a new id never renders the previous record's data.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setData(null)
    setError(null)
    setLoading(true)
  }, [depsKey])

  useEffect(() => {
    const abort = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    fetcher(abort.signal)
      .then((result) => {
        if (abort.signal.aborted) return
        setData(result)
        setError(null)
        setLoading(false)
      })
      .catch((err: Error) => {
        if (err.name === 'AbortError' || abort.signal.aborted) return
        setError(err)
        setLoading(false)
      })
      .finally(() => {
        if (abort.signal.aborted || intervalMs === undefined) return
        timer = setTimeout(() => {
          setTrigger((n) => n + 1)
        }, intervalMs)
      })

    return () => {
      abort.abort()
      if (timer !== undefined) {
        clearTimeout(timer)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [trigger, intervalMs, ...deps])

  return { data, error, loading, refetch }
}
