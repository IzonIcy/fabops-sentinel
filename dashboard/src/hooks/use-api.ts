'use client'

import { useState, useEffect, useCallback, useRef } from 'react'

interface UseApiResult<T> {
  data: T | null
  error: Error | null
  loading: boolean
  refetch: () => void
}

// Fetches data and owns the request state. Pass intervalMs to poll. The next
// request is scheduled only after the previous one settles, so a slow response
// never overlaps the next tick, and loading only flips on the first load.
export function useApi<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  deps: unknown[] = [],
  intervalMs?: number,
): UseApiResult<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [loading, setLoading] = useState(true)
  const [trigger, setTrigger] = useState(0)
  const loadedRef = useRef(false)

  const refetch = useCallback(() => {
    setTrigger((n) => n + 1)
  }, [])

  useEffect(() => {
    const abort = new AbortController()
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined

    if (!loadedRef.current) {
      setLoading(true)
      setError(null)
    }

    fetcher(abort.signal)
      .then((result) => {
        if (cancelled) return
        loadedRef.current = true
        setData(result)
        setError(null)
        setLoading(false)
      })
      .catch((err: Error) => {
        if (err.name === 'AbortError' || cancelled) return
        loadedRef.current = true
        setError(err)
        setLoading(false)
      })
      .finally(() => {
        if (cancelled || intervalMs === undefined) return
        timer = setTimeout(() => {
          setTrigger((n) => n + 1)
        }, intervalMs)
      })

    return () => {
      cancelled = true
      abort.abort()
      if (timer !== undefined) {
        clearTimeout(timer)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [trigger, intervalMs, ...deps])

  return { data, error, loading, refetch }
}
