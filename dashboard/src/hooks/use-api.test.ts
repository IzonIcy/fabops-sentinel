import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useApi } from './use-api'

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('useApi', () => {
  it('loads once and then reports not loading', async () => {
    const fetcher = vi.fn().mockResolvedValue(['a'])

    const { result } = renderHook(() => useApi(fetcher))
    expect(result.current.loading).toBe(true)

    await act(async () => {})
    expect(result.current.data).toEqual(['a'])
    expect(result.current.loading).toBe(false)
    expect(fetcher).toHaveBeenCalledTimes(1)
  })

  it('starts the next poll only after the previous request settles', async () => {
    const first = deferred<string[]>()
    const second = deferred<string[]>()
    const fetcher = vi
      .fn<() => Promise<string[]>>()
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise)

    renderHook(() => useApi(fetcher, [], 1_000))
    expect(fetcher).toHaveBeenCalledTimes(1)

    // Twenty seconds of ticks while the first request hangs: no overlap.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(20_000)
    })
    expect(fetcher).toHaveBeenCalledTimes(1)

    await act(async () => {
      first.resolve(['a'])
    })
    await act(async () => {})
    expect(fetcher).toHaveBeenCalledTimes(1)

    // The next request is scheduled from the settle, not from mount.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_000)
    })
    expect(fetcher).toHaveBeenCalledTimes(2)
  })

  it('keeps polling after a failed request', async () => {
    const fetcher = vi
      .fn<() => Promise<string[]>>()
      .mockRejectedValueOnce(new Error('boom'))
      .mockResolvedValueOnce(['a'])

    const { result } = renderHook(() => useApi(fetcher, [], 1_000))
    await act(async () => {})
    expect(result.current.error?.message).toBe('boom')

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1_000)
    })
    expect(fetcher).toHaveBeenCalledTimes(2)
    expect(result.current.error).toBeNull()
    expect(result.current.data).toEqual(['a'])
  })

  it('clears the record when deps change, so a new id never renders the old one', async () => {
    const fetcher = (id: number) => Promise.resolve([`machine-${id}`])

    const { result, rerender } = renderHook(
      ({ id }) => useApi(() => fetcher(id), [id]),
      { initialProps: { id: 1 } },
    )

    await act(async () => {})
    expect(result.current.data).toEqual(['machine-1'])
    expect(result.current.loading).toBe(false)

    rerender({ id: 2 })
    expect(result.current.data).toBeNull()
    expect(result.current.loading).toBe(true)

    await act(async () => {})
    expect(result.current.data).toEqual(['machine-2'])
    expect(result.current.loading).toBe(false)
  })

  it('keeps the current data on a refetch, so polling does not flash the skeleton', async () => {
    const fetcher = vi.fn().mockResolvedValue(['a'])
    const { result } = renderHook(() => useApi(fetcher))

    await act(async () => {})
    act(() => {
      result.current.refetch()
    })

    expect(result.current.data).toEqual(['a'])
    expect(result.current.loading).toBe(false)

    await act(async () => {})
    expect(fetcher).toHaveBeenCalledTimes(2)
    expect(result.current.data).toEqual(['a'])
  })

  it('aborts the request on unmount and drops its result', async () => {
    const pending = deferred<string[]>()
    let signal: AbortSignal | undefined
    const fetcher = vi.fn((incoming: AbortSignal) => {
      signal = incoming
      return pending.promise
    })

    const { unmount } = renderHook(() => useApi(fetcher))
    unmount()

    expect(signal?.aborted).toBe(true)

    // Resolving after unmount must not warn or throw.
    await act(async () => {
      pending.resolve(['a'])
    })
  })
})
