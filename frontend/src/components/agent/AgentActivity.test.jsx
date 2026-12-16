import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import AgentActivity from './AgentActivity.jsx'

afterEach(cleanup)

describe('AgentActivity', () => {
  it('shows a concise tool name, status, and result', () => {
    render(
      <AgentActivity
        activities={[
          {
            tool_call_id: 'call-1',
            tool_name: 'multiply',
            arguments: '{"a":25,"b":40}',
            status: 'completed',
            result: 1000,
          },
        ]}
      />,
    )

    expect(screen.getByText('multiply')).toBeTruthy()
    expect(screen.getByText('1000')).toBeTruthy()
    expect(screen.getByText('Completed')).toBeTruthy()
    expect(screen.queryByText(/a = 25/)).toBeNull()
  })
})
