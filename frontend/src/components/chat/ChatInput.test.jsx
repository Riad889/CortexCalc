import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ChatInput from './ChatInput.jsx'

afterEach(cleanup)

function ControlledChatInput({ onSend }) {
  const [value, setValue] = useState('')
  return <ChatInput value={value} onChange={setValue} onSend={onSend} />
}

describe('ChatInput', () => {
  it('sends on Enter and clears the draft after success', async () => {
    const onSend = vi.fn().mockResolvedValue(true)
    render(<ControlledChatInput onSend={onSend} />)

    const input = screen.getByRole('textbox', {
      name: 'Message CortexCalc',
    })
    fireEvent.change(input, { target: { value: '  Calculate 3 × 4  ' } })
    fireEvent.keyDown(input, { key: 'Enter' })

    await waitFor(() => expect(onSend).toHaveBeenCalledWith('Calculate 3 × 4'))
    await waitFor(() => expect(input.value).toBe(''))
  })

  it('keeps the draft after a failed send and Shift+Enter does not submit', async () => {
    const onSend = vi.fn().mockResolvedValue(false)
    render(<ControlledChatInput onSend={onSend} />)

    const input = screen.getByRole('textbox', {
      name: 'Message CortexCalc',
    })
    fireEvent.change(input, { target: { value: 'Keep this text' } })
    fireEvent.keyDown(input, { key: 'Enter', shiftKey: true })
    expect(onSend).not.toHaveBeenCalled()

    fireEvent.keyDown(input, { key: 'Enter' })
    await waitFor(() => expect(onSend).toHaveBeenCalledTimes(1))
    expect(input.value).toBe('Keep this text')
  })
})
