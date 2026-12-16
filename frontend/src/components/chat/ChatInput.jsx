import { ArrowUp, Sparkles } from 'lucide-react'
import { useState } from 'react'
import {
  Box,
  Button,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
  useTheme,
} from '@mui/material'
import { motion, useReducedMotion } from 'framer-motion'

function ChatInput({
  value,
  onChange,
  onSend,
  inputRef,
  disabled = false,
  isSending = false,
}) {
  const [isFocused, setIsFocused] = useState(false)
  const shouldReduceMotion = useReducedMotion()
  const theme = useTheme()
  const canSend = Boolean(value.trim()) && !disabled && !isSending

  const submitDraft = async () => {
    const content = value.trim()
    if (!content || disabled || isSending) {
      return
    }

    const sent = await onSend(content)
    if (sent) {
      onChange('')
    }
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    void submitDraft()
  }

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      void submitDraft()
    }
  }

  return (
    <Box
      component="form"
      onSubmit={handleSubmit}
      onFocusCapture={() => setIsFocused(true)}
      onBlurCapture={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) {
          setIsFocused(false)
        }
      }}
      sx={{ width: '100%', maxWidth: 850, mx: 'auto' }}
    >
      <Paper
        component={motion.div}
        variant="outlined"
        animate={{
          y: isFocused ? -2 : 0,
          boxShadow: isFocused
            ? '0 0 0 1px rgba(167,139,250,0.2), 0 18px 46px rgba(92,67,158,0.2)'
            : '0 12px 38px rgba(0,0,0,0.18)',
        }}
        transition={{
          duration: shouldReduceMotion ? 0 : 0.22,
          ease: 'easeOut',
        }}
        sx={{
          p: { xs: 1.1, sm: 1.35 },
          borderRadius: 3.5,
          borderColor: 'divider',
          backgroundColor: 'background.paper',
          '&:focus-within': {
            borderColor: 'rgba(167, 139, 250, 0.55)',
          },
        }}
      >
        <Stack spacing={0.35}>
          <Stack
            direction="row"
            spacing={1}
            sx={{ alignItems: 'flex-end', minWidth: 0 }}
          >
            <TextField
              fullWidth
              multiline
              minRows={1}
              maxRows={6}
              value={value}
              disabled={disabled || isSending}
              placeholder="Ask CortexCalc anything..."
              onChange={(event) => onChange(event.target.value)}
              onKeyDown={handleKeyDown}
              inputRef={inputRef}
              slotProps={{ htmlInput: { 'aria-label': 'Message CortexCalc' } }}
              sx={{
                flex: 1,
                minWidth: 0,
                '& .MuiOutlinedInput-root': {
                  p: 0.8,
                  alignItems: 'flex-start',
                  '& fieldset, &:hover fieldset, &.Mui-focused fieldset': {
                    border: 0,
                  },
                },
                '& .MuiInputBase-input': {
                  fontSize: 14,
                  lineHeight: 1.6,
                  py: 0.4,
                },
              }}
            />
            <Box
              component={motion.div}
              whileHover={canSend && !shouldReduceMotion ? { scale: 1.06 } : undefined}
              whileTap={canSend && !shouldReduceMotion ? { scale: 0.94 } : undefined}
              sx={{ display: 'flex', flex: '0 0 auto' }}
            >
              <Button
                type="submit"
                variant="contained"
                aria-label="Send message"
                disabled={!canSend}
                sx={{
                  minWidth: 42,
                  width: 42,
                  height: 42,
                  p: 0,
                  borderRadius: 2.5,
                  color: theme.palette.primary.contrastText,
                  background:
                    'linear-gradient(135deg, #c0aaff 0%, #9876ed 55%, #7c66ce 100%)',
                  '&:hover': {
                    background:
                      'linear-gradient(135deg, #d1c0ff 0%, #a88cf4 55%, #8874db 100%)',
                  },
                }}
              >
                {isSending ? (
                  <CircularProgress size={18} color="inherit" />
                ) : (
                  <ArrowUp size={19} />
                )}
              </Button>
            </Box>
          </Stack>
          <Typography
            variant="caption"
            sx={{
              pl: 0.8,
              display: 'flex',
              alignItems: 'center',
              gap: 0.65,
              color: 'text.secondary',
              opacity: 0.75,
            }}
          >
            <Sparkles size={12} color="#b9a2ff" />
            Enter to send · Shift + Enter for a new line
          </Typography>
        </Stack>
      </Paper>
    </Box>
  )
}

export default ChatInput
