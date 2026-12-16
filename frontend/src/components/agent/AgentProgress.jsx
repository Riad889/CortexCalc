import { useEffect, useState } from 'react'
import { Box, CircularProgress, Stack, Typography } from '@mui/material'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'

const statusPhrases = [
  'Working on your request',
  'Checking the calculation',
  'Preparing a clear answer',
  'Almost there',
]

function AgentProgress({ isSending, activities }) {
  const shouldReduceMotion = useReducedMotion()
  const [phraseIndex, setPhraseIndex] = useState(0)
  const activeTool = [...activities]
    .reverse()
    .find((activity) => activity.status === 'running')
  const label = activeTool
    ? `Running ${activeTool.tool_name}`
    : statusPhrases[phraseIndex]

  useEffect(() => {
    if (!isSending) {
      return undefined
    }

    const timer = window.setInterval(() => {
      setPhraseIndex((index) => (index + 1) % statusPhrases.length)
    }, 1700)
    return () => window.clearInterval(timer)
  }, [isSending])

  if (!isSending) {
    return null
  }

  return (
    <Box
      role="status"
      aria-live="polite"
      sx={{ width: '100%', maxWidth: 850, mx: 'auto', mt: 1.8 }}
    >
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <CircularProgress size={14} thickness={5} />
        <AnimatePresence mode="wait" initial={false}>
          <Typography
            component={motion.span}
            key={label}
            initial={shouldReduceMotion ? false : { opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={shouldReduceMotion ? undefined : { opacity: 0, y: -4 }}
            transition={{ duration: shouldReduceMotion ? 0 : 0.18 }}
            variant="body2"
            sx={{ color: 'text.secondary', fontSize: 13 }}
          >
            {label}
          </Typography>
        </AnimatePresence>
      </Stack>
    </Box>
  )
}

export default AgentProgress
