export function getVisibleMessages(messages) {
  return messages.filter(
    (message) =>
      (message.role === 'user' ||
        (message.role === 'assistant' &&
          (!Array.isArray(message.tool_calls) || message.tool_calls.length === 0))) &&
      message.content.trim().length > 0,
  )
}
