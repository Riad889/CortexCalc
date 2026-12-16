import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from './client.js'
import { runMessageJob } from './jobs.js'

const sessionId = '550e8400-e29b-41d4-a716-446655440000'
const runId = 'ac0b9a2c-f160-4aa3-96ad-8f8722f03dd3'
const statusUrl = `/api/v1/sessions/${sessionId}/messages/jobs/${runId}/`

afterEach(() => {
  vi.restoreAllMocks()
})

describe('runMessageJob', () => {
  it('submits a job, polls ordered events, and returns the completed result', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: {
        run_id: runId,
        session_id: sessionId,
        status: 'queued',
        status_url: statusUrl,
      },
    })
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValueOnce({
        data: {
          run_id: runId,
          session_id: sessionId,
          status: 'running',
          events: [
            {
              sequence: 1,
              name: 'agent_started',
              data: { session_id: sessionId },
            },
          ],
          next_cursor: 1,
          result: null,
          error: null,
        },
      })
      .mockResolvedValueOnce({
        data: {
          run_id: runId,
          session_id: sessionId,
          status: 'succeeded',
          events: [
            {
              sequence: 2,
              name: 'tool_completed',
              data: {
                tool_call_id: 'call-1',
                tool_name: 'add',
                arguments: '{"a":2,"b":3}',
                result: 5,
              },
            },
            {
              sequence: 3,
              name: 'message',
              data: {
                message_id: '42',
                role: 'assistant',
                content: 'The result is 5.',
              },
            },
          ],
          next_cursor: 3,
          result: {
            session_id: sessionId,
            response: 'The result is 5.',
            message_id: '42',
          },
          error: null,
        },
      })
    const onEvent = vi.fn()

    await expect(
      runMessageJob(sessionId, '  Add 2 and 3.  ', { onEvent, pollIntervalMs: 0 }),
    ).resolves.toEqual({
      session_id: sessionId,
      response: 'The result is 5.',
      message_id: '42',
    })

    expect(post).toHaveBeenCalledWith(
      `/api/v1/sessions/${sessionId}/messages/`,
      { content: 'Add 2 and 3.' },
      { signal: undefined },
    )
    expect(get).toHaveBeenNthCalledWith(1, statusUrl, {
      params: { after: 0 },
      signal: undefined,
    })
    expect(get).toHaveBeenNthCalledWith(2, statusUrl, {
      params: { after: 1 },
      signal: undefined,
    })
    expect(onEvent.mock.calls.map(([event]) => event.name)).toEqual([
      'agent_started',
      'tool_completed',
      'message',
    ])
  })

  it('surfaces a failed worker result with its agent error', async () => {
    vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: {
        run_id: runId,
        session_id: sessionId,
        status: 'queued',
        status_url: statusUrl,
      },
    })
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: {
        run_id: runId,
        session_id: sessionId,
        status: 'failed',
        events: [
          {
            sequence: 1,
            name: 'agent_error',
            data: {
              code: 'llm_error',
              message: 'The model request failed.',
            },
          },
        ],
        next_cursor: 1,
        result: null,
        error: 'The model request failed.',
      },
    })
    const onEvent = vi.fn()

    await expect(
      runMessageJob(sessionId, 'Hello.', { onEvent, pollIntervalMs: 0 }),
    ).rejects.toMatchObject({
      name: 'AgentJobError',
      code: 'llm_error',
      message: 'The model request failed.',
    })
    expect(onEvent).toHaveBeenCalledTimes(1)
  })

  it('rejects invalid input and an already-aborted request', async () => {
    const post = vi.spyOn(apiClient, 'post')
    const controller = new AbortController()
    controller.abort()

    await expect(runMessageJob('invalid', 'Hello.')).rejects.toThrow(
      'A valid conversation session ID is required.',
    )
    await expect(
      runMessageJob(sessionId, 'Hello.', { signal: controller.signal }),
    ).rejects.toBeDefined()
    expect(post).not.toHaveBeenCalled()
  })
})
