import { useCallback, useEffect, useRef } from 'react'
import { useMutation, useQueries, useQueryClient } from '@tanstack/react-query'
import {
  createSession as createSessionRequest,
  deleteSession as deleteSessionRequest,
  getSession,
  renameSession as renameSessionRequest,
} from '../api/sessions.js'
import { getApiErrorMessage, isApiNotFoundError } from '../api/errors.js'
import { useAppStore } from '../store/appStore.js'

export const sessionKeys = {
  all: ['sessions'],
  detail: (sessionId) => ['sessions', sessionId],
}

function useSessionLifecycle() {
  const queryClient = useQueryClient()
  const sessionIds = useAppStore((state) => state.sessionIds)
  const activeSessionId = useAppStore((state) => state.activeSessionId)
  const selectSession = useAppStore((state) => state.selectSession)
  const createRequestInFlight = useRef(false)
  const initialSessionAttempted = useRef(false)

  const createMutation = useMutation({
    mutationFn: createSessionRequest,
    onSuccess: (session) => {
      useAppStore.getState().addSession(session.id)
      queryClient.setQueryData(sessionKeys.detail(session.id), session)
    },
  })
  const createSessionMutation = createMutation.mutate

  const createNewSession = useCallback(() => {
    if (createRequestInFlight.current) {
      return
    }

    createRequestInFlight.current = true
    createSessionMutation(undefined, {
      onSettled: () => {
        createRequestInFlight.current = false
      },
    })
  }, [createSessionMutation])

  useEffect(() => {
    if (sessionIds.length === 0 && !initialSessionAttempted.current) {
      initialSessionAttempted.current = true
      createNewSession()
    }
  }, [createNewSession, sessionIds.length])

  const sessionQueries = useQueries({
    queries: sessionIds.map((sessionId) => ({
      queryKey: sessionKeys.detail(sessionId),
      queryFn: () => getSession(sessionId),
      staleTime: 30_000,
      retry: (failureCount, error) => !isApiNotFoundError(error) && failureCount < 1,
    })),
  })

  const deleteMutation = useMutation({
    mutationFn: async (sessionId) => {
      try {
        await deleteSessionRequest(sessionId)
      } catch (error) {
        if (!isApiNotFoundError(error)) {
          throw error
        }
      }
      return sessionId
    },
    onSuccess: (sessionId) => {
      useAppStore.getState().removeSession(sessionId)
      queryClient.removeQueries({ queryKey: sessionKeys.detail(sessionId) })
    },
  })

  const renameMutation = useMutation({
    mutationFn: ({ sessionId, title }) => renameSessionRequest(sessionId, title),
    onSuccess: (session) => {
      queryClient.setQueryData(sessionKeys.detail(session.id), session)
    },
  })

  const sessions = sessionIds.map((id, index) => ({
    id,
    data: sessionQueries[index]?.data,
    isLoading: sessionQueries[index]?.isLoading ?? false,
    error: sessionQueries[index]?.error ?? null,
  }))
  const activeSession =
    sessions.find((session) => session.id === activeSessionId) ?? null
  const sessionLoadError = sessionQueries.find(
    (query) => query.isError && !isApiNotFoundError(query.error),
  )?.error

  return {
    sessions,
    activeSession,
    activeSessionId,
    isCreatingSession: createMutation.isPending,
    createError: createMutation.error
      ? getApiErrorMessage(
          createMutation.error,
          'Could not create a conversation session.',
        )
      : null,
    sessionLoadError: sessionLoadError
      ? getApiErrorMessage(sessionLoadError, 'Could not load conversation sessions.')
      : null,
    retrySessionLoads: () => sessionQueries.forEach((query) => query.refetch()),
    deleteError: deleteMutation.error
      ? getApiErrorMessage(deleteMutation.error, 'Could not delete the conversation.')
      : null,
    deletingSessionId: deleteMutation.isPending ? deleteMutation.variables : null,
    createNewSession,
    selectSession,
    deleteSession: (sessionId) => deleteMutation.mutate(sessionId),
    renameSession: (sessionId, title, callbacks) =>
      renameMutation.mutate({ sessionId, title }, callbacks),
    renameError: renameMutation.error
      ? getApiErrorMessage(renameMutation.error, 'Could not rename the conversation.')
      : null,
    renamingSessionId: renameMutation.isPending
      ? (renameMutation.variables?.sessionId ?? null)
      : null,
  }
}

export default useSessionLifecycle
