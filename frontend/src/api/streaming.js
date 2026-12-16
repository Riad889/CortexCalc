import { apiClient } from './client.js'
import { isValidSessionId } from './sessions.js'

const SSE_EVENT_NAMES = new Set([
  'agent_started',
  'tool_started',
  'tool_completed',
  'tool_failed',
  'message',
  'agent_completed',
  'agent_error',
])

export class AgentStreamError extends Error {
  constructor(message, code = 'agent_error') {
    super(message)
    this.name = 'AgentStreamError'
    this.code = code
  }
}

export function createSseParser(onEvent) {
  let buffer = ''
  let eventName = ''
  let dataLines = []

  const dispatch = () => {
    if (dataLines.length > 0) {
      onEvent({ event: eventName || 'message', data: dataLines.join('\n') })
    }
    eventName = ''
    dataLines = []
  }

  const processLine = (line) => {
    if (line === '') {
      dispatch()
      return
    }
    if (line.startsWith(':')) {
      return
    }

    const separator = line.indexOf(':')
    const field = separator === -1 ? line : line.slice(0, separator)
    let value = separator === -1 ? '' : line.slice(separator + 1)
    if (value.startsWith(' ')) {
      value = value.slice(1)
    }

    if (field === 'event') {
      eventName = value
    } else if (field === 'data') {
      dataLines.push(value)
    }
  }

  return (chunk, final = false) => {
    buffer += chunk
    while (true) {
      const lineBreak = buffer.search(/[\r\n]/)
      if (lineBreak === -1) {
        break
      }
      if (buffer[lineBreak] === '\r' && lineBreak === buffer.length - 1 && !final) {
        break
      }

      const line = buffer.slice(0, lineBreak)
      const delimiterLength =
        buffer[lineBreak] === '\r' && buffer[lineBreak + 1] === '\n' ? 2 : 1
      buffer = buffer.slice(lineBreak + delimiterLength)
      processLine(line)
    }

    if (final) {
      if (buffer) {
        processLine(buffer)
        buffer = ''
      }
      dispatch()
    }
  }
}

export async function* readSseEvents(stream) {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  const events = []
  let wakeReader = null
  let finished = false
  let parseError = null

  const parser = createSseParser((event) => {
    events.push(event)
    wakeReader?.()
    wakeReader = null
  })

  try {
    while (true) {
      if (events.length > 0) {
        yield events.shift()
        continue
      }
      if (parseError) {
        throw parseError
      }
      if (finished) {
        break
      }

      const readPromise = reader.read().then(
        ({ value, done }) => {
          parser(decoder.decode(value, { stream: !done }), done)
          if (done) {
            finished = true
          }
          wakeReader?.()
          wakeReader = null
        },
        (error) => {
          parseError = error
          finished = true
          wakeReader?.()
          wakeReader = null
        },
      )

      if (events.length === 0 && !finished) {
        await new Promise((resolve) => {
          wakeReader = resolve
        })
      }
      await readPromise
    }
  } finally {
    reader.releaseLock()
  }
}

function validateEvent({ event, data }) {
  if (!SSE_EVENT_NAMES.has(event)) {
    throw new Error('The backend sent an unsupported agent event.')
  }

  let payload
  try {
    payload = JSON.parse(data)
  } catch {
    throw new Error('The backend sent an invalid agent event.')
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new Error('The backend sent an invalid agent event.')
  }

  if (
    (event === 'tool_started' ||
      event === 'tool_completed' ||
      event === 'tool_failed') &&
    (typeof payload.tool_call_id !== 'string' ||
      typeof payload.tool_name !== 'string' ||
      typeof payload.arguments !== 'string')
  ) {
    throw new Error('The backend sent an invalid tool activity event.')
  }

  if (event === 'tool_completed' && !Number.isFinite(payload.result)) {
    throw new Error('The backend sent an invalid tool result event.')
  }
  if (
    event === 'tool_failed' &&
    (typeof payload.error !== 'string' || !payload.error.trim())
  ) {
    throw new Error('The backend sent an invalid tool error event.')
  }
  if (
    event === 'message' &&
    (typeof payload.message_id !== 'string' ||
      payload.role !== 'assistant' ||
      typeof payload.content !== 'string')
  ) {
    throw new Error('The backend sent an invalid assistant message event.')
  }
  if (
    event === 'agent_error' &&
    (typeof payload.code !== 'string' || typeof payload.message !== 'string')
  ) {
    throw new Error('The backend sent an invalid agent error event.')
  }

  return { name: event, data: payload }
}

function getHttpErrorMessage(body, status) {
  try {
    const payload = JSON.parse(body)
    const message = payload?.error?.message ?? payload?.detail
    if (typeof message === 'string' && message.trim()) {
      return message
    }
  } catch {
    return `The backend request failed (${status}).`
  }
  return `The backend request failed (${status}).`
}

export async function streamMessage(sessionId, content, options = {}) {
  if (!isValidSessionId(sessionId)) {
    throw new TypeError('A valid conversation session ID is required.')
  }
  if (typeof content !== 'string' || !content.trim()) {
    throw new TypeError('Message content must not be empty.')
  }

  const baseUrl = (apiClient.defaults.baseURL ?? '').replace(/\/+$/, '')
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 90_000)
  const abortRequest = () => controller.abort()
  if (options.signal?.aborted) {
    controller.abort()
  } else {
    options.signal?.addEventListener('abort', abortRequest, { once: true })
  }

  try {
    const response = await fetch(
      `${baseUrl}/api/v1/sessions/${encodeURIComponent(sessionId)}/messages/stream/`,
      {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ content: content.trim() }),
        signal: controller.signal,
      },
    )

    if (!response.ok) {
      throw new Error(getHttpErrorMessage(await response.text(), response.status))
    }
    if (!response.body) {
      throw new Error('The backend did not provide an agent event stream.')
    }

    let agentError = null
    let completed = false
    let finalMessage = null

    for await (const rawEvent of readSseEvents(response.body)) {
      const event = validateEvent(rawEvent)
      options.onEvent?.(event)
      if (event.name === 'agent_error') {
        agentError = new AgentStreamError(event.data.message, event.data.code)
      } else if (event.name === 'agent_completed') {
        completed = true
      } else if (event.name === 'message') {
        finalMessage = event.data
      }
    }

    if (agentError) {
      throw agentError
    }
    if (!completed || !finalMessage) {
      throw new Error('The agent stream ended before a final response arrived.')
    }

    return {
      session_id: sessionId,
      response: finalMessage.content,
      message_id: finalMessage.message_id,
    }
  } finally {
    window.clearTimeout(timeout)
    options.signal?.removeEventListener('abort', abortRequest)
  }
}
