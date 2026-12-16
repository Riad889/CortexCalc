import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from './client.js'
import { getMessages, sendMessage } from './messages.js'

const sessionId = '550e8400-e29b-41d4-a716-446655440000'
const userMessage = {
  id: 1,
  role: 'user',
  content: 'Add 2 and 3.',
  tool_calls: [],
  tool_name: null,
  tool_call_id: null,
  created_at: '2026-12-10T02:00:00Z',
}
const assistantMessage = {
  ...userMessage,
  id: 2,
  role: 'assistant',
  content: 'The result is 5.',
  created_at: '2026-12-10T02:00:01Z',
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('message API', () => {
  it('loads all pages of conversation history in chronological order', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValueOnce({
        data: {
          count: 2,
          next: 'http://localhost/api/v1/sessions/example/messages/?page=2',
          previous: null,
          results: [userMessage],
        },
      })
      .mockResolvedValueOnce({
        data: {
          count: 2,
          next: null,
          previous: 'http://localhost/api/v1/sessions/example/messages/?page=1',
          results: [assistantMessage],
        },
      })

    await expect(getMessages(sessionId)).resolves.toEqual([
      userMessage,
      assistantMessage,
    ])
    expect(get).toHaveBeenNthCalledWith(1, `/api/v1/sessions/${sessionId}/messages/`, {
      params: { page: 1, page_size: 100 },
    })
    expect(get).toHaveBeenNthCalledWith(2, `/api/v1/sessions/${sessionId}/messages/`, {
      params: { page: 2, page_size: 100 },
    })
  })

  it('posts a trimmed message and returns validated messages', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: {
        session_id: sessionId,
        response: 'The result is 5.',
        messages: [userMessage, assistantMessage],
        tool_activity: [],
      },
    })

    await expect(sendMessage(sessionId, '  Add 2 and 3.  ')).resolves.toEqual({
      session_id: sessionId,
      response: 'The result is 5.',
      messages: [userMessage, assistantMessage],
      tool_activity: [],
    })
    expect(post).toHaveBeenCalledWith(
      `/api/v1/sessions/${sessionId}/messages/`,
      { content: 'Add 2 and 3.' },
      { timeout: 90_000 },
    )
  })

  it('rejects malformed paginated message responses', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: { count: 1, next: null, results: [{ id: 'invalid' }] },
    })

    await expect(getMessages(sessionId)).rejects.toThrow(
      'The backend returned an invalid conversation message.',
    )
  })
})
