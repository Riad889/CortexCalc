import { useCallback } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getApiErrorMessage } from '../api/errors.js'
import { getMessages } from '../api/messages.js'
import { isValidSessionId } from '../api/sessions.js'
import { streamMessage } from '../api/streaming.js'
import { sessionKeys } from './useSessionLifecycle.js'

export const messageKeys = {
  list: (sessionId) => ['sessions', sessionId, 'messages'],
}

export function useConversationMessages(sessionId) {
  const query = useQuery({
    queryKey: messageKeys.list(sessionId),
    queryFn: () => getMessages(sessionId),
    enabled: isValidSessionId(sessionId),
    staleTime: 30_000,
  })

  return {
    messages: query.data ?? [],
    isLoading: query.isPending && query.fetchStatus !== 'idle',
    error: query.error
      ? getApiErrorMessage(query.error, 'Could not load conversation history.')
      : null,
    refetch: query.refetch,
  }
}

export function useSendMessage(sessionId) {
  const queryClient = useQueryClient()
  const mutation = useMutation({
    mutationFn: ({ content, options }) => streamMessage(sessionId, content, options),
    retry: 0,
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: messageKeys.list(sessionId),
      })
      await queryClient.invalidateQueries({
        queryKey: sessionKeys.detail(sessionId),
      })
    },
    onError: () =>
      queryClient.invalidateQueries({
        queryKey: messageKeys.list(sessionId),
      }),
  })
  const { mutateAsync } = mutation
  const sendMessage = useCallback(
    (content, options) => mutateAsync({ content, options }),
    [mutateAsync],
  )

  return {
    sendMessage,
    isSending: mutation.isPending,
    error: mutation.error
      ? getApiErrorMessage(
          mutation.error,
          'Could not send your message. Your text remains available to retry.',
        )
      : null,
  }
}
