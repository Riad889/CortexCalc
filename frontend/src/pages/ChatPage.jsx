import AppLayout from '../components/layout/AppLayout.jsx'
import ChatWindow from '../components/chat/ChatWindow.jsx'
import useSessionLifecycle from '../hooks/useSessionLifecycle.js'
import { useConversationMessages, useSendMessage } from '../hooks/useMessages.js'

function ChatPage() {
  const sessionState = useSessionLifecycle()
  const sessionId = sessionState.activeSessionId
  const messageState = useConversationMessages(sessionId)
  const sendState = useSendMessage(sessionId)

  return (
    <AppLayout sessionState={sessionState}>
      <ChatWindow
        key={sessionId ?? 'no-session'}
        sessionId={sessionId}
        messages={messageState.messages}
        isLoading={messageState.isLoading}
        historyError={messageState.error}
        onRetryHistory={messageState.refetch}
        onSend={sendState.sendMessage}
        isSending={sendState.isSending}
        sendError={sendState.error}
      />
    </AppLayout>
  )
}

export default ChatPage
