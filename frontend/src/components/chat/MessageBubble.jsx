import { useEffect, useRef, useState } from 'react'
import { Check, Copy, Sparkles } from 'lucide-react'
import { Box, IconButton, Stack, Tooltip, Typography, useTheme } from '@mui/material'
import ReactMarkdown from 'react-markdown'
import { motion, useReducedMotion } from 'framer-motion'

function MessageBubble({ message, pending = false }) {
  const isUser = message.role === 'user'
  const shouldReduceMotion = useReducedMotion()
  const theme = useTheme()
  const codeBackground =
    theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.055)' : 'rgba(32,29,43,0.06)'
  const inlineCodeBackground =
    theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.08)' : 'rgba(32,29,43,0.08)'
  const [copyStatus, setCopyStatus] = useState('idle')
  const resetCopyTimer = useRef(null)

  useEffect(() => () => window.clearTimeout(resetCopyTimer.current), [])

  const copyResponse = async () => {
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error('Clipboard access is unavailable.')
      }
      await navigator.clipboard.writeText(message.content)
      setCopyStatus('copied')
      window.clearTimeout(resetCopyTimer.current)
      resetCopyTimer.current = window.setTimeout(() => setCopyStatus('idle'), 1600)
    } catch {
      setCopyStatus('error')
      window.clearTimeout(resetCopyTimer.current)
      resetCopyTimer.current = window.setTimeout(() => setCopyStatus('idle'), 2200)
    }
  }

  return (
    <Box
      component={motion.div}
      initial={shouldReduceMotion ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: shouldReduceMotion ? 0 : 0.22, ease: 'easeOut' }}
      sx={{
        display: 'flex',
        justifyContent: isUser ? 'flex-end' : 'flex-start',
        width: '100%',
      }}
    >
      <Box sx={{ width: 'fit-content', maxWidth: { xs: '94%', sm: '84%' } }}>
        <Stack
          direction="row"
          spacing={0.85}
          sx={{
            alignItems: 'center',
            justifyContent: isUser ? 'flex-end' : 'flex-start',
            mb: 0.75,
          }}
        >
          {!isUser && <Sparkles size={14} color="#b9a2ff" />}
          <Typography
            variant="caption"
            sx={{ color: 'text.secondary', fontWeight: 600 }}
          >
            {isUser ? 'You' : 'CortexCalc'}
          </Typography>
          <Typography
            component="time"
            variant="caption"
            dateTime={message.created_at}
            sx={{ color: 'text.secondary', opacity: 0.65, fontSize: 10.5 }}
          >
            {pending ? 'Sending' : formatTimestamp(message.created_at)}
          </Typography>
          {!isUser && !pending && (
            <Tooltip
              title={
                copyStatus === 'copied'
                  ? 'Copied'
                  : copyStatus === 'error'
                    ? 'Could not copy response'
                    : 'Copy response'
              }
            >
              <IconButton
                size="small"
                aria-label={
                  copyStatus === 'copied'
                    ? 'Response copied'
                    : copyStatus === 'error'
                      ? 'Could not copy response'
                      : 'Copy response'
                }
                onClick={copyResponse}
                sx={{
                  width: 27,
                  height: 27,
                  color:
                    copyStatus === 'copied'
                      ? 'success.main'
                      : copyStatus === 'error'
                        ? 'error.main'
                        : 'text.secondary',
                }}
              >
                {copyStatus === 'copied' ? <Check size={14} /> : <Copy size={14} />}
              </IconButton>
            </Tooltip>
          )}
        </Stack>
        <Box
          sx={{
            px: isUser ? 1.8 : 0,
            py: isUser ? 1.3 : 0,
            borderRadius: isUser ? '18px 18px 5px 18px' : 0,
            border: isUser ? '1px solid rgba(167, 139, 250, 0.19)' : 0,
            bgcolor: isUser ? 'rgba(132, 103, 210, 0.16)' : 'transparent',
            color: 'text.primary',
            overflowWrap: 'anywhere',
            whiteSpace: isUser ? 'pre-wrap' : 'normal',
            opacity: pending ? 0.72 : 1,
            '& p:first-of-type': { mt: 0 },
            '& p:last-child': { mb: 0 },
            '& p': { my: 1.2, lineHeight: 1.75 },
            '& ul, & ol': { pl: 3, lineHeight: 1.75 },
            '& pre': {
              overflowX: 'auto',
              p: 1.5,
              borderRadius: 2,
              bgcolor: codeBackground,
            },
            '& :not(pre) > code': {
              px: 0.5,
              py: 0.15,
              borderRadius: 0.75,
              bgcolor: inlineCodeBackground,
            },
            '& a': { color: 'primary.light' },
          }}
        >
          {isUser ? message.content : <ReactMarkdown>{message.content}</ReactMarkdown>}
        </Box>
      </Box>
    </Box>
  )
}

function formatTimestamp(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  return date.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  })
}

export default MessageBubble
