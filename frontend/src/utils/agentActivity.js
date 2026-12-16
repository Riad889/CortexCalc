function parseToolResult(message) {
  try {
    const payload = JSON.parse(message.content)
    if (payload && typeof payload === 'object' && typeof payload.error === 'string') {
      return { status: 'failed', error: payload.error }
    }
    if (payload && typeof payload === 'object' && Object.hasOwn(payload, 'result')) {
      return { status: 'completed', result: payload.result }
    }
  } catch {
    return { status: 'completed', result: message.content }
  }
  return { status: 'completed', result: message.content }
}

export function getPersistedToolActivities(messages) {
  const toolResults = new Map(
    messages
      .filter((message) => message.role === 'tool' && message.tool_call_id)
      .map((message) => [message.tool_call_id, message]),
  )

  return messages.flatMap((message) => {
    if (message.role !== 'assistant' || !Array.isArray(message.tool_calls)) {
      return []
    }

    return message.tool_calls.flatMap((toolCall) => {
      const callId = toolCall?.id
      const name = toolCall?.function?.name
      if (typeof callId !== 'string' || typeof name !== 'string') {
        return []
      }

      const resultMessage = toolResults.get(callId)
      const outcome = resultMessage
        ? parseToolResult(resultMessage)
        : { status: 'pending' }

      return [
        {
          tool_call_id: callId,
          tool_name: name,
          arguments:
            typeof toolCall.function.arguments === 'string'
              ? toolCall.function.arguments
              : '',
          ...outcome,
        },
      ]
    })
  })
}

export function updateToolActivities(activities, event) {
  const data = event.data
  const status =
    event.name === 'tool_started'
      ? 'running'
      : event.name === 'tool_completed'
        ? 'completed'
        : event.name === 'tool_failed'
          ? 'failed'
          : null

  if (!status) {
    return activities
  }

  const nextActivity = {
    tool_call_id: data.tool_call_id,
    tool_name: data.tool_name,
    arguments: data.arguments,
    status,
    result: data.result,
    error: data.error,
  }
  const index = activities.findIndex(
    (activity) => activity.tool_call_id === data.tool_call_id,
  )
  if (index === -1) {
    return [...activities, nextActivity]
  }

  return activities.map((activity, activityIndex) =>
    activityIndex === index ? { ...activity, ...nextActivity } : activity,
  )
}
