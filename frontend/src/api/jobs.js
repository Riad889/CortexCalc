import { apiClient } from './client.js'
import { isValidSessionId } from './sessions.js'

const TASK_STATES = new Set(['queued', 'running', 'succeeded', 'failed'])
const AGENT_EVENT_NAMES = new Set([
  'agent_started',
  'tool_started',
  'tool_completed',
  'tool_failed',
  'message',
  'agent_completed',
  'agent_error',
])
const RUN_ID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

export class AgentJobError extends Error {
  constructor(message, code = 'agent_error') {
    super(message)
    this.name = 'AgentJobError'
    this.code = code
  }
}

function validateAgentEvent(event) {
  if (
    !event ||
    typeof event !== 'object' ||
    !AGENT_EVENT_NAMES.has(event.name) ||
    !event.data ||
    typeof event.data !== 'object' ||
    Array.isArray(event.data)
  ) {
    throw new Error('The backend returned an invalid agent event.')
  }

  const { data } = event
  if (
    ['tool_started', 'tool_completed', 'tool_failed'].includes(event.name) &&
    (typeof data.tool_call_id !== 'string' ||
      typeof data.tool_name !== 'string' ||
      typeof data.arguments !== 'string')
  ) {
    throw new Error('The backend returned an invalid tool activity event.')
  }
  if (event.name === 'tool_completed' && !Number.isFinite(data.result)) {
    throw new Error('The backend returned an invalid tool result event.')
  }
  if (
    event.name === 'tool_failed' &&
    (typeof data.error !== 'string' || !data.error.trim())
  ) {
    throw new Error('The backend returned an invalid tool error event.')
  }
  if (
    event.name === 'message' &&
    (typeof data.message_id !== 'string' ||
      data.role !== 'assistant' ||
      typeof data.content !== 'string')
  ) {
    throw new Error('The backend returned an invalid assistant message event.')
  }
  if (
    event.name === 'agent_error' &&
    (typeof data.code !== 'string' || typeof data.message !== 'string')
  ) {
    throw new Error('The backend returned an invalid agent error event.')
  }

  return { name: event.name, data }
}

function validateJobSubmission(data, sessionId) {
  if (
    !data ||
    typeof data !== 'object' ||
    typeof data.run_id !== 'string' ||
    !RUN_ID_PATTERN.test(data.run_id) ||
    !TASK_STATES.has(data.status) ||
    data.session_id !== sessionId ||
    data.status_url !==
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/messages/jobs/${encodeURIComponent(data.run_id)}/`
  ) {
    throw new Error('The backend returned an invalid message task.')
  }
  return { runId: data.run_id, statusUrl: data.status_url }
}

function validateJobSnapshot(data, runId, sessionId, after) {
  if (
    !data ||
    typeof data !== 'object' ||
    data.run_id !== runId ||
    data.session_id !== sessionId ||
    !TASK_STATES.has(data.status) ||
    !Array.isArray(data.events) ||
    !Number.isInteger(data.next_cursor) ||
    data.next_cursor < after ||
    (data.error !== null && typeof data.error !== 'string')
  ) {
    throw new Error('The backend returned an invalid message task status.')
  }

  let previousSequence = after
  const events = data.events.map((event) => {
    if (!Number.isInteger(event?.sequence) || event.sequence <= previousSequence) {
      throw new Error('The backend returned an invalid task event sequence.')
    }
    previousSequence = event.sequence
    return validateAgentEvent(event)
  })

  if (data.next_cursor < previousSequence) {
    throw new Error('The backend returned an invalid task event cursor.')
  }

  if (data.status === 'succeeded') {
    const result = data.result
    if (
      !result ||
      typeof result !== 'object' ||
      result.session_id !== data.session_id ||
      typeof result.response !== 'string' ||
      typeof result.message_id !== 'string'
    ) {
      throw new Error('The backend returned an invalid message task result.')
    }
  }

  return { ...data, events }
}

function waitForNextPoll(delay, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new DOMException('Aborted', 'AbortError'))
      return
    }

    const timeoutId = setTimeout(() => {
      signal?.removeEventListener('abort', handleAbort)
      resolve()
    }, delay)
    const handleAbort = () => {
      clearTimeout(timeoutId)
      reject(signal.reason ?? new DOMException('Aborted', 'AbortError'))
    }
    signal?.addEventListener('abort', handleAbort, { once: true })
  })
}

export async function runMessageJob(
  sessionId,
  content,
  { signal, onEvent, pollIntervalMs = 500 } = {},
) {
  if (!isValidSessionId(sessionId)) {
    throw new TypeError('A valid conversation session ID is required.')
  }
  if (typeof content !== 'string' || !content.trim()) {
    throw new TypeError('Message content must not be empty.')
  }
  if (signal?.aborted) {
    throw signal.reason ?? new DOMException('Aborted', 'AbortError')
  }

  const sessionPath = `/api/v1/sessions/${encodeURIComponent(sessionId)}`
  const submission = await apiClient.post(
    `${sessionPath}/messages/`,
    { content: content.trim() },
    { signal },
  )
  const { runId, statusUrl } = validateJobSubmission(submission.data, sessionId)
  let cursor = 0

  while (true) {
    const response = await apiClient.get(statusUrl, {
      params: { after: cursor },
      signal,
    })
    const snapshot = validateJobSnapshot(response.data, runId, sessionId, cursor)

    for (const event of snapshot.events) {
      onEvent?.(event)
    }
    cursor = snapshot.next_cursor

    if (snapshot.status === 'succeeded') {
      return snapshot.result
    }
    if (snapshot.status === 'failed') {
      const errorEvent = [...snapshot.events]
        .reverse()
        .find((event) => event.name === 'agent_error')
      throw new AgentJobError(
        errorEvent?.data.message || snapshot.error || 'The message task failed.',
        errorEvent?.data.code || 'task_failed',
      )
    }

    await waitForNextPoll(pollIntervalMs, signal)
  }
}
