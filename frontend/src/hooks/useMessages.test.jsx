import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as messageApi from '../api/messages.js'
import * as streamingApi from '../api/streaming.js'
import { messageKeys, useConversationMessages, useSendMessage } from './useMessages.js'

const sessionId = '550e8400-e29b-41d4-a716-446655440000'
const existingMessage = {
  id: 1,
  role: 'user',
  content: 'Add 2 and 3.',
  tool_calls: [],
  tool_name: null,
  tool_call_id: null,
  created_at: '2026-12-10T02:00:00Z',
}
const assistantMessage = {
  ...existingMessage,
  id: 2,
  role: 'assistant',
  content: 'The result is 5.',
  created_at: '2026-12-10T02:00:01Z',
}

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  queryClient.setQueryData(messageKeys.list(sessionId), [existingMessage])

  function Wrapper({ children }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  }

  return { queryClient, Wrapper }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('useSendMessage', () => {
  it('streams a message and refreshes persisted history on completion', async () => {
    const streamMessageRequest = vi
      .spyOn(streamingApi, 'streamMessage')
      .mockResolvedValue({
        session_id: sessionId,
        response: 'The result is 5.',
        message_id: String(assistantMessage.id),
      })
    vi.spyOn(messageApi, 'getMessages').mockResolvedValue([
      existingMessage,
      assistantMessage,
    ])
    const { queryClient, Wrapper } = createWrapper()
    const onEvent = vi.fn()
    const options = { onEvent, signal: new AbortController().signal }
    const { result } = renderHook(
      () => ({
        conversation: useConversationMessages(sessionId),
        send: useSendMessage(sessionId),
      }),
      { wrapper: Wrapper },
    )

    await act(async () => {
      await result.current.send.sendMessage('Add 2 and 3.', options)
    })

    await waitFor(() => {
      expect(queryClient.getQueryData(messageKeys.list(sessionId))).toEqual([
        existingMessage,
        assistantMessage,
      ])
    })
    expect(streamMessageRequest).toHaveBeenCalledWith(
      sessionId,
      'Add 2 and 3.',
      options,
    )
  })
})
