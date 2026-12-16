import { useEffect, useRef } from 'react'
import { Box, Stack } from '@mui/material'
import AgentActivity from '../agent/AgentActivity.jsx'
import AgentProgress from '../agent/AgentProgress.jsx'
import { getPersistedToolActivities } from '../../utils/agentActivity.js'
import MessageBubble from './MessageBubble.jsx'

function buildTimeline(messages, pendingMessage, streamActivities) {
  const persistedActivities = new Map(
    getPersistedToolActivities(messages).map((activity) => [
      activity.tool_call_id,
      activity,
    ]),
  )
  const streamedActivities = new Map(
    streamActivities.map((activity) => [activity.tool_call_id, activity]),
  )
  const representedCallIds = new Set()
  const timeline = []

  for (const message of messages) {
    if (
      message.role === 'assistant' &&
      Array.isArray(message.tool_calls) &&
      message.tool_calls.length > 0
    ) {
      const activities = message.tool_calls.flatMap((toolCall) => {
        const callId = toolCall?.id
        if (typeof callId !== 'string') {
          return []
        }
        representedCallIds.add(callId)
        const persisted = persistedActivities.get(callId)
        const streamed = streamedActivities.get(callId)
        return [streamed ? { ...persisted, ...streamed } : persisted].filter(Boolean)
      })
      if (activities.length > 0) {
        timeline.push({
          type: 'activity',
          key: `tool-activity-${message.id}`,
          activities,
        })
      }
    }

    if (
      (message.role === 'user' ||
        (message.role === 'assistant' &&
          (!Array.isArray(message.tool_calls) || message.tool_calls.length === 0))) &&
      message.content.trim()
    ) {
      timeline.push({ type: 'message', key: message.id, message })
    }
  }

  const lastUserMessage = [...messages]
    .reverse()
    .find((message) => message.role === 'user')
  const pendingTime = pendingMessage
    ? new Date(pendingMessage.created_at).getTime()
    : Number.NaN
  const persistedPendingTime = lastUserMessage
    ? new Date(lastUserMessage.created_at).getTime()
    : Number.NaN
  const pendingAlreadyPersisted =
    pendingMessage &&
    lastUserMessage?.content === pendingMessage.content &&
    Number.isFinite(pendingTime) &&
    Number.isFinite(persistedPendingTime) &&
    persistedPendingTime >= pendingTime - 1000

  if (pendingMessage && !pendingAlreadyPersisted) {
    timeline.push({
      type: 'message',
      key: pendingMessage.id,
      message: pendingMessage,
      pending: true,
    })
  }

  const unpersistedActivities = streamActivities.filter(
    (activity) => !representedCallIds.has(activity.tool_call_id),
  )
  if (unpersistedActivities.length > 0) {
    timeline.push({
      type: 'activity',
      key: 'live-tool-activity',
      activities: unpersistedActivities,
    })
  }

  return timeline
}

function MessageList({
  messages,
  pendingMessage = null,
  toolActivities = [],
  isSending = false,
}) {
  const timeline = buildTimeline(messages, pendingMessage, toolActivities)
  const lastItem = timeline[timeline.length - 1]
  const lastItemActivityStatus =
    lastItem?.type === 'activity'
      ? lastItem.activities.map((activity) => activity.status).join(',')
      : null
  const lastItemMessageContent =
    lastItem?.type === 'message' ? lastItem.message.content : null
  const endOfMessagesRef = useRef(null)

  useEffect(() => {
    endOfMessagesRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }, [isSending, lastItem?.key, lastItemActivityStatus, lastItemMessageContent])

  return (
    <Box
      role="log"
      aria-label="Conversation messages"
      aria-live="polite"
      sx={{ width: '100%', maxWidth: 850, mx: 'auto' }}
    >
      <Stack spacing={3.5}>
        {timeline.map((item) =>
          item.type === 'activity' ? (
            <AgentActivity key={item.key} activities={item.activities} />
          ) : (
            <MessageBubble
              key={item.key}
              message={item.message}
              pending={item.pending}
            />
          ),
        )}
        {isSending && <AgentProgress isSending activities={toolActivities} />}
      </Stack>
      <Box ref={endOfMessagesRef} />
    </Box>
  )
}

export default MessageList
