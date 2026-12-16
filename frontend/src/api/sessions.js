import { apiClient } from './client.js'

const sessionIdPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

function validateSession(data) {
  if (
    !data ||
    typeof data !== 'object' ||
    typeof data.id !== 'string' ||
    !sessionIdPattern.test(data.id) ||
    typeof data.title !== 'string' ||
    typeof data.created_at !== 'string' ||
    typeof data.updated_at !== 'string' ||
    !Number.isInteger(data.message_count) ||
    data.message_count < 0
  ) {
    throw new Error('The backend returned an invalid conversation session.')
  }

  return {
    id: data.id,
    title: data.title,
    created_at: data.created_at,
    updated_at: data.updated_at,
    message_count: data.message_count,
  }
}

export async function createSession() {
  const response = await apiClient.post('/api/v1/sessions/', {})
  return validateSession(response.data)
}

export async function getSession(sessionId) {
  const response = await apiClient.get(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/`,
  )
  return validateSession(response.data)
}

export async function renameSession(sessionId, title) {
  const response = await apiClient.patch(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/`,
    { title },
  )
  return validateSession(response.data)
}

export async function deleteSession(sessionId) {
  await apiClient.delete(`/api/v1/sessions/${encodeURIComponent(sessionId)}/`)
}

export function isValidSessionId(sessionId) {
  return typeof sessionId === 'string' && sessionIdPattern.test(sessionId)
}
