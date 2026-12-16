import { apiClient } from './client.js'
import { isValidSessionId } from './sessions.js'

const MESSAGE_ROLES = new Set(['system', 'user', 'assistant', 'tool'])
const PAGE_SIZE = 100

function validateMessage(message) {
  if (
    !message ||
    typeof message !== 'object' ||
    !Number.isInteger(message.id) ||
    message.id < 1 ||
    !MESSAGE_ROLES.has(message.role) ||
    typeof message.content !== 'string' ||
    !Array.isArray(message.tool_calls) ||
    (message.tool_name !== null && typeof message.tool_name !== 'string') ||
    (message.tool_call_id !== null && typeof message.tool_call_id !== 'string') ||
    typeof message.created_at !== 'string'
  ) {
    throw new Error('The backend returned an invalid conversation message.')
  }

  return {
    id: message.id,
    role: message.role,
    content: message.content,
    tool_calls: message.tool_calls,
    tool_name: message.tool_name,
    tool_call_id: message.tool_call_id,
    created_at: message.created_at,
  }
}

function validateMessages(messages) {
  if (!Array.isArray(messages)) {
    throw new Error('The backend returned an invalid message list.')
  }
  return messages.map(validateMessage)
}

export async function getMessages(sessionId) {
  if (!isValidSessionId(sessionId)) {
    throw new TypeError('A valid conversation session ID is required.')
  }

  const messages = []
  let page = 1

  while (true) {
    const response = await apiClient.get(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}/messages/`,
      { params: { page, page_size: PAGE_SIZE } },
    )
    const pageData = response.data

    if (
      !pageData ||
      typeof pageData !== 'object' ||
      !Number.isInteger(pageData.count) ||
      pageData.count < 0 ||
      !Array.isArray(pageData.results) ||
      (pageData.next !== null && typeof pageData.next !== 'string')
    ) {
      throw new Error('The backend returned an invalid message page.')
    }

    messages.push(...validateMessages(pageData.results))
    if (pageData.next === null) {
      return messages
    }
    page += 1
  }
}
