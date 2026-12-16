import { StrictMode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as sessionApi from '../api/sessions.js'
import { useAppStore } from '../store/appStore.js'
import useSessionLifecycle from './useSessionLifecycle.js'

const firstSession = {
  id: '550e8400-e29b-41d4-a716-446655440000',
  title: 'New conversation',
  created_at: '2026-12-10T02:00:00Z',
  updated_at: '2026-12-10T02:00:00Z',
  message_count: 0,
}
const secondSession = {
  ...firstSession,
  id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
}

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return function Wrapper({ children }) {
    return (
      <StrictMode>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </StrictMode>
    )
  }
}

beforeEach(() => {
  useAppStore.setState({ sessionIds: [], activeSessionId: null })
  useAppStore.persist.clearStorage()
  localStorage.clear()
})

afterEach(() => {
  useAppStore.setState({ sessionIds: [], activeSessionId: null })
  useAppStore.persist.clearStorage()
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('useSessionLifecycle', () => {
  it('creates one session on an empty browser, including under StrictMode', async () => {
    vi.spyOn(sessionApi, 'createSession').mockResolvedValue(firstSession)
    vi.spyOn(sessionApi, 'getSession').mockResolvedValue(firstSession)

    const { result } = renderHook(() => useSessionLifecycle(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.activeSessionId).toBe(firstSession.id)
    })
    expect(sessionApi.createSession).toHaveBeenCalledTimes(1)
  })

  it('restores known sessions and switches/deletes the active session', async () => {
    useAppStore.getState().addSession(firstSession.id)
    useAppStore.getState().addSession(secondSession.id)
    vi.spyOn(sessionApi, 'getSession').mockImplementation(async (id) =>
      id === firstSession.id ? firstSession : secondSession,
    )
    vi.spyOn(sessionApi, 'deleteSession').mockResolvedValue(undefined)
    vi.spyOn(sessionApi, 'renameSession').mockResolvedValue({
      ...firstSession,
      title: 'Budget planning',
    })

    const { result } = renderHook(() => useSessionLifecycle(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.sessions.every((session) => session.data)).toBe(true)
    })
    act(() => result.current.selectSession(firstSession.id))
    expect(result.current.activeSessionId).toBe(firstSession.id)

    act(() => result.current.renameSession(firstSession.id, 'Budget planning'))
    await waitFor(() => {
      expect(
        result.current.sessions.find((session) => session.id === firstSession.id).data
          .title,
      ).toBe('Budget planning')
    })

    act(() => result.current.deleteSession(firstSession.id))
    await waitFor(() => {
      expect(result.current.activeSessionId).toBe(secondSession.id)
    })
    expect(useAppStore.getState().sessionIds).toEqual([secondSession.id])
    expect(sessionApi.deleteSession).toHaveBeenCalledWith(firstSession.id)
    expect(sessionApi.renameSession).toHaveBeenCalledWith(
      firstSession.id,
      'Budget planning',
    )
  })
})
