import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'
import { isValidSessionId } from '../api/sessions.js'

function normalizeSessionIds(value) {
  if (!Array.isArray(value)) {
    return []
  }

  return [...new Set(value.filter(isValidSessionId))]
}

export const useAppStore = create(
  persist(
    (set) => ({
      sessionIds: [],
      activeSessionId: null,

      addSession: (sessionId) => {
        if (!isValidSessionId(sessionId)) {
          throw new TypeError('A valid conversation session ID is required.')
        }

        set((state) => ({
          sessionIds: [sessionId, ...state.sessionIds.filter((id) => id !== sessionId)],
          activeSessionId: sessionId,
        }))
      },

      selectSession: (sessionId) => {
        set((state) => {
          if (!state.sessionIds.includes(sessionId)) {
            return state
          }
          return { activeSessionId: sessionId }
        })
      },

      removeSession: (sessionId) => {
        set((state) => {
          const sessionIds = state.sessionIds.filter((id) => id !== sessionId)
          return {
            sessionIds,
            activeSessionId:
              state.activeSessionId === sessionId
                ? (sessionIds[0] ?? null)
                : state.activeSessionId,
          }
        })
      },
    }),
    {
      name: 'cortexcalc-session-index',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: ({ sessionIds, activeSessionId }) => ({
        sessionIds,
        activeSessionId,
      }),
      merge: (persistedState, currentState) => {
        const persisted =
          persistedState && typeof persistedState === 'object' ? persistedState : {}
        const sessionIds = normalizeSessionIds(persisted.sessionIds)
        const activeSessionId = isValidSessionId(persisted.activeSessionId)
          ? persisted.activeSessionId
          : null

        return {
          ...currentState,
          sessionIds,
          activeSessionId: sessionIds.includes(activeSessionId)
            ? activeSessionId
            : (sessionIds[0] ?? null),
        }
      },
    },
  ),
)
