import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { getVisibleMessages } from '../../utils/messages.js'
import MessageList from './MessageList.jsx'

const userMessage = {
  id: 1,
  role: 'user',
  content: 'What is 2 + 3?',
  created_at: '2026-12-10T02:00:00Z',
}
const assistantMessage = {
  id: 2,
  role: 'assistant',
  content: '**The result is 5.**',
  created_at: '2026-12-10T02:00:01Z',
}
const toolMessage = {
  id: 3,
  role: 'tool',
  content: '5',
  created_at: '2026-12-10T02:00:00.500Z',
}
const assistantToolCall = {
  id: 4,
  role: 'assistant',
  content: 'Internal private reasoning must not be shown.',
  tool_calls: [
    {
      id: 'call-2',
      type: 'function',
      function: {
        name: 'multiply',
        arguments: '{"a":25,"b":40}',
      },
    },
  ],
  created_at: '2026-12-10T02:00:02Z',
}
const multiplyResult = {
  ...toolMessage,
  id: 5,
  tool_name: 'multiply',
  tool_call_id: 'call-2',
  content: '{"result":1000}',
}

afterEach(cleanup)

describe('MessageList', () => {
  it('shows user and assistant messages as markdown, but not tool results', () => {
    render(<MessageList messages={[userMessage, toolMessage, assistantMessage]} />)

    expect(screen.getByText('What is 2 + 3?')).toBeTruthy()
    expect(screen.getByText('The result is 5.').tagName).toBe('STRONG')
    expect(screen.queryByText('5')).toBeNull()
  })

  it('excludes blank assistant messages and internal tool messages', () => {
    expect(
      getVisibleMessages([
        userMessage,
        toolMessage,
        { ...assistantMessage, id: 4, content: '  ' },
      ]),
    ).toEqual([userMessage])
  })

  it('shows persisted tool activity but hides tool-call reasoning', () => {
    render(
      <MessageList
        messages={[
          userMessage,
          assistantToolCall,
          multiplyResult,
          { ...assistantMessage, id: 6, content: 'The result is 1000.' },
        ]}
      />,
    )

    expect(screen.getByText('multiply')).toBeTruthy()
    expect(screen.getByText('1000')).toBeTruthy()
    expect(
      screen.queryByText('Internal private reasoning must not be shown.'),
    ).toBeNull()
  })
})
