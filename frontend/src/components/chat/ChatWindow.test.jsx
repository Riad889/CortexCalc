import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ChatWindow from './ChatWindow.jsx'

afterEach(cleanup)

describe('ChatWindow', () => {
  it('places a suggested prompt in the composer without sending it', () => {
    const onSend = vi.fn()
    render(
      <ChatWindow
        sessionId="550e8400-e29b-41d4-a716-446655440000"
        messages={[]}
        isLoading={false}
        historyError={null}
        onRetryHistory={vi.fn()}
        onSend={onSend}
        isSending={false}
        sendError={null}
      />,
    )

    fireEvent.click(
      screen.getByRole('button', {
        name: /Calculate 125 multiplied by 48/,
      }),
    )

    expect(screen.getByRole('textbox', { name: 'Message CortexCalc' }).value).toBe(
      'Calculate 125 multiplied by 48',
    )
    expect(onSend).not.toHaveBeenCalled()
  })
})
