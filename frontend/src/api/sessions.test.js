import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from './client.js'
import { createSession, deleteSession, getSession, renameSession } from './sessions.js'

const session = {
  id: '550e8400-e29b-41d4-a716-446655440000',
  title: 'New conversation',
  created_at: '2026-12-10T02:00:00Z',
  updated_at: '2026-12-10T02:00:00Z',
  message_count: 0,
}

afterEach(() => {
  vi.restoreAllMocks()
})

it('renames a session and validates the response', async () => {
  const patch = vi.spyOn(apiClient, 'patch').mockResolvedValue({
    data: { ...session, title: 'Budget planning' },
  })

  await expect(renameSession(session.id, 'Budget planning')).resolves.toEqual({
    ...session,
    title: 'Budget planning',
  })
  expect(patch).toHaveBeenCalledWith(`/api/v1/sessions/${session.id}/`, {
    title: 'Budget planning',
  })
})

describe('session API', () => {
  it('creates a session and validates the backend response', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: session })

    await expect(createSession()).resolves.toEqual(session)
    expect(post).toHaveBeenCalledWith('/api/v1/sessions/', {})
  })

  it('loads session details using an encoded ID', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: session })

    await expect(getSession(session.id)).resolves.toEqual(session)
    expect(get).toHaveBeenCalledWith(`/api/v1/sessions/${session.id}/`)
  })

  it('deletes a session', async () => {
    const remove = vi.spyOn(apiClient, 'delete').mockResolvedValue({ status: 204 })

    await deleteSession(session.id)
    expect(remove).toHaveBeenCalledWith(`/api/v1/sessions/${session.id}/`)
  })

  it('rejects malformed session responses', async () => {
    vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { id: 'not-a-uuid' } })

    await expect(createSession()).rejects.toThrow(
      'The backend returned an invalid conversation session.',
    )
  })
})
