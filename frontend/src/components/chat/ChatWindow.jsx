import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material'
import { motion, useReducedMotion } from 'framer-motion'
import { RefreshCw } from 'lucide-react'
import { updateToolActivities } from '../../utils/agentActivity.js'
import { getVisibleMessages } from '../../utils/messages.js'
import ChatInput from './ChatInput.jsx'
import MessageList from './MessageList.jsx'
import WelcomeScreen from './WelcomeScreen.jsx'

function ChatWindow({
  sessionId,
  messages,
  isLoading,
  historyError,
  onRetryHistory,
  onSend,
  isSending,
  sendError,
}) {
  const shouldReduceMotion = useReducedMotion()
  const [draft, setDraft] = useState('')
  const [pendingMessage, setPendingMessage] = useState(null)
  const [toolActivities, setToolActivities] = useState([])
  const sendInFlight = useRef(false)
  const abortController = useRef(null)
  const chatInputRef = useRef(null)
  const hasVisibleMessages = getVisibleMessages(messages).length > 0

  useEffect(() => () => abortController.current?.abort(), [])

  const handleAgentEvent = useCallback((event) => {
    if (event.name === 'agent_started') {
      setToolActivities([])
      return
    }
    setToolActivities((activities) => updateToolActivities(activities, event))
  }, [])

  const handleSend = useCallback(
    (content) => {
      if (sendInFlight.current || !sessionId) {
        return Promise.resolve(false)
      }

      sendInFlight.current = true
      const controller = new AbortController()
      abortController.current = controller
      setToolActivities([])
      setPendingMessage({
        id: `pending-${Date.now()}`,
        role: 'user',
        content,
        tool_calls: [],
        tool_name: null,
        tool_call_id: null,
        created_at: new Date().toISOString(),
      })

      return onSend(content, {
        signal: controller.signal,
        onEvent: handleAgentEvent,
      })
        .then(
          () => true,
          () => false,
        )
        .finally(() => {
          sendInFlight.current = false
          if (abortController.current === controller) {
            abortController.current = null
          }
          setPendingMessage(null)
        })
    },
    [handleAgentEvent, onSend, sessionId],
  )
  const handlePrompt = (prompt) => {
    setDraft(prompt)
    chatInputRef.current?.focus()
  }

  let content
  if (isLoading) {
    content = (
      <Stack
        role="status"
        sx={{ alignItems: 'center', justifyContent: 'center', flex: 1, gap: 1.5 }}
      >
        <CircularProgress size={24} />
        <Typography variant="body2" color="text.secondary">
          Loading conversation...
        </Typography>
      </Stack>
    )
  } else if (historyError) {
    content = (
      <Stack sx={{ alignItems: 'center', justifyContent: 'center', flex: 1, px: 3 }}>
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              startIcon={<RefreshCw size={15} />}
              onClick={() => void onRetryHistory()}
            >
              Retry
            </Button>
          }
          sx={{ maxWidth: 620 }}
        >
          {historyError}
        </Alert>
      </Stack>
    )
  } else if (hasVisibleMessages || pendingMessage) {
    content = (
      <Box
        component={motion.div}
        initial={shouldReduceMotion ? false : { opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: shouldReduceMotion ? 0 : 0.25 }}
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: 'auto',
          px: { xs: 2.25, sm: 4, md: 5 },
          pt: { xs: 3, md: 4 },
          pb: 4,
        }}
      >
        <MessageList
          messages={messages}
          pendingMessage={pendingMessage}
          toolActivities={toolActivities}
          isSending={isSending}
        />
      </Box>
    )
  } else {
    content = <WelcomeScreen onPrompt={handlePrompt} disabled={!sessionId} />
  }

  return (
    <Box
      sx={{
        display: 'flex',
        flex: 1,
        minHeight: 0,
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {content}
      <Box
        sx={{
          px: { xs: 2, sm: 3.5, md: 5 },
          pt: { xs: 1.25, sm: 2 },
          pb: { xs: 2, sm: 3 },
          borderTop: hasVisibleMessages ? '1px solid' : 0,
          borderColor: 'divider',
          bgcolor: 'background.default',
        }}
      >
        {sendError && (
          <Alert
            severity="error"
            sx={{ width: '100%', maxWidth: 850, mx: 'auto', mb: 1.25 }}
          >
            {sendError}
          </Alert>
        )}
        <ChatInput
          value={draft}
          onChange={setDraft}
          onSend={handleSend}
          inputRef={chatInputRef}
          disabled={!sessionId || isLoading || Boolean(historyError)}
          isSending={isSending}
        />
      </Box>
    </Box>
  )
}

export default ChatWindow
