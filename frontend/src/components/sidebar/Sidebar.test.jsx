import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Sidebar from './Sidebar.jsx'

afterEach(cleanup)

describe('Sidebar conversation renaming', () => {
  it('submits the edited title and closes after success', async () => {
    const onRenameSession = vi.fn((_sessionId, _title, callbacks) =>
      callbacks.onSuccess(),
    )
    const sessionId = '550e8400-e29b-41d4-a716-446655440000'

    render(
      <Sidebar
        expanded
        mobile={false}
        mobileOpen={false}
        onClose={vi.fn()}
        sessions={[
          {
            id: sessionId,
            data: { title: 'Example conversation', message_count: 2 },
            isLoading: false,
            error: null,
          },
        ]}
        activeSessionId={sessionId}
        isCreatingSession={false}
        createError={null}
        sessionLoadError={null}
        deleteError={null}
        deletingSessionId={null}
        renameError={null}
        renamingSessionId={null}
        onNewSession={vi.fn()}
        onSelectSession={vi.fn()}
        onDeleteSession={vi.fn()}
        onRenameSession={onRenameSession}
        onRetrySessionLoads={vi.fn()}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Rename Example conversation' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Conversation name' }), {
      target: { value: 'Monthly budget' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(onRenameSession).toHaveBeenCalledWith(
      sessionId,
      'Monthly budget',
      expect.objectContaining({ onSuccess: expect.any(Function) }),
    )
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Rename conversation' })).toBeNull()
    })
  })
})
