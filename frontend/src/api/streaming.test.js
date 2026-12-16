import { afterEach, describe, expect, it, vi } from 'vitest'
import { streamMessage } from './streaming.js'

const sessionId = '550e8400-e29b-41d4-a716-446655440000'

function createStream(chunks) {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk))
      }
      controller.close()
    },
  })
}

function frame(event, data) {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('streamMessage', () => {
  it('parses split and coalesced SSE frames, exposing only explicit tool events', async () => {
    const streamText = [
      frame('agent_started', { session_id: sessionId }),
      frame('tool_started', {
        tool_call_id: 'call-1',
        tool_name: 'multiply',
        arguments: '{"a":25,"b":40}',
      }),
      frame('tool_completed', {
        tool_call_id: 'call-1',
        tool_name: 'multiply',
        arguments: '{"a":25,"b":40}',
        result: 1000,
      }),
      frame('message', {
        message_id: '23',
        role: 'assistant',
        content: 'The result is 1000.',
      }),
      frame('agent_completed', { iterations: 2 }),
    ].join('')
    const splitAt = streamText.indexOf('arguments') + 7
    const fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      body: createStream([
        streamText.slice(0, splitAt),
        streamText.slice(splitAt, splitAt + 17),
        streamText.slice(splitAt + 17),
      ]),
    })
    vi.stubGlobal('fetch', fetch)
    const onEvent = vi.fn()

    await expect(
      streamMessage(sessionId, '  Multiply 25 by 40.  ', { onEvent }),
    ).resolves.toEqual({
      session_id: sessionId,
      response: 'The result is 1000.',
      message_id: '23',
    })

    expect(fetch).toHaveBeenCalledWith(
      `/api/v1/sessions/${sessionId}/messages/stream/`,
      expect.objectContaining({
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ content: 'Multiply 25 by 40.' }),
      }),
    )
    expect(onEvent.mock.calls.map(([event]) => event.name)).toEqual([
      'agent_started',
      'tool_started',
      'tool_completed',
      'message',
      'agent_completed',
    ])
    expect(onEvent.mock.calls[1][0].data).toEqual({
      tool_call_id: 'call-1',
      tool_name: 'multiply',
      arguments: '{"a":25,"b":40}',
    })
  })

  it('surfaces streamed agent errors to the caller', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        body: createStream([
          frame('agent_started', { session_id: sessionId }),
          frame('agent_error', {
            code: 'llm_error',
            message: 'The local model request failed.',
          }),
        ]),
      }),
    )
    const onEvent = vi.fn()

    await expect(streamMessage(sessionId, 'Hello.', { onEvent })).rejects.toMatchObject(
      {
        name: 'AgentStreamError',
        code: 'llm_error',
        message: 'The local model request failed.',
      },
    )
    expect(onEvent).toHaveBeenCalledTimes(2)
  })
})
