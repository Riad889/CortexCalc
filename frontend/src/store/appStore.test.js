import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { useAppStore } from './appStore.js'

const firstSessionId = '550e8400-e29b-41d4-a716-446655440000'
const secondSessionId = '7c9e6679-7425-40de-944b-e07fc1f90ae7'
const storageKey = 'cortexcalc-session-index'

beforeEach(() => {
  useAppStore.setState({ sessionIds: [], activeSessionId: null })
  useAppStore.persist.clearStorage()
  localStorage.clear()
})

afterEach(() => {
  useAppStore.setState({ sessionIds: [], activeSessionId: null })
  useAppStore.persist.clearStorage()
  localStorage.clear()
})

describe('conversation session index', () => {
  it('keeps new sessions first and selects the most recently created', () => {
    useAppStore.getState().addSession(firstSessionId)
    useAppStore.getState().addSession(secondSessionId)
    useAppStore.getState().addSession(firstSessionId)

    expect(useAppStore.getState().sessionIds).toEqual([firstSessionId, secondSessionId])
    expect(useAppStore.getState().activeSessionId).toBe(firstSessionId)
  })

  it('switches sessions and selects a remaining session after deletion', () => {
    useAppStore.getState().addSession(firstSessionId)
    useAppStore.getState().addSession(secondSessionId)
    useAppStore.getState().selectSession(firstSessionId)
    useAppStore.getState().removeSession(firstSessionId)

    expect(useAppStore.getState().sessionIds).toEqual([secondSessionId])
    expect(useAppStore.getState().activeSessionId).toBe(secondSessionId)
  })

  it('persists only session IDs and the active session', () => {
    useAppStore.getState().addSession(firstSessionId)

    const stored = JSON.parse(localStorage.getItem(storageKey))

    expect(stored.state).toEqual({
      sessionIds: [firstSessionId],
      activeSessionId: firstSessionId,
    })
    expect(stored.state).not.toHaveProperty('messages')
  })

  it('restores a valid active session from the stored index', async () => {
    localStorage.setItem(
      storageKey,
      JSON.stringify({
        state: {
          sessionIds: [firstSessionId, secondSessionId],
          activeSessionId: secondSessionId,
        },
        version: 1,
      }),
    )

    await useAppStore.persist.rehydrate()

    expect(useAppStore.getState().sessionIds).toEqual([firstSessionId, secondSessionId])
    expect(useAppStore.getState().activeSessionId).toBe(secondSessionId)
  })

  it('rejects invalid session IDs from API callers', () => {
    expect(() => useAppStore.getState().addSession('invalid')).toThrow(
      'A valid conversation session ID is required.',
    )
  })
})
