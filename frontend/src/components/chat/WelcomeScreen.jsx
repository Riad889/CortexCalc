import { motion, useReducedMotion } from 'framer-motion'
import { Braces, Divide, Plus, Sparkles, X } from 'lucide-react'
import { Box, ButtonBase, Paper, Stack, Typography, useTheme } from '@mui/material'

const suggestions = [
  {
    icon: X,
    prompt: 'Calculate 125 multiplied by 48',
    detail: 'Multiplication',
    tint: '#b59bff',
  },
  {
    icon: Divide,
    prompt: 'Divide 1500 by 25',
    detail: 'Division',
    tint: '#75ddce',
  },
  {
    icon: Plus,
    prompt: 'Add 450 and 780',
    detail: 'Addition',
    tint: '#f2bb79',
  },
  {
    icon: Braces,
    prompt: 'Explain the previous calculation',
    detail: 'Conversation',
    tint: '#f292ab',
  },
]

function WelcomeScreen({ onPrompt, disabled = false }) {
  const theme = useTheme()
  const shouldReduceMotion = useReducedMotion()

  return (
    <Box
      sx={{
        display: 'grid',
        flex: 1,
        placeItems: 'center',
        px: { xs: 2.25, sm: 4, md: 5 },
        py: { xs: 5, md: 7 },
        overflowY: 'auto',
      }}
    >
      <Box
        component={motion.div}
        initial={shouldReduceMotion ? false : { opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: shouldReduceMotion ? 0 : 0.55, ease: 'easeOut' }}
        sx={{ width: '100%', maxWidth: 760, mx: 'auto' }}
      >
        <Stack sx={{ alignItems: 'center', textAlign: 'center' }}>
          <Stack
            direction="row"
            spacing={0.8}
            sx={{
              alignItems: 'center',
              px: 1.35,
              py: 0.75,
              mb: 3.2,
              borderRadius: 20,
              border: `1px solid ${theme.palette.divider}`,
              bgcolor: 'action.hover',
              color: 'primary.light',
            }}
          >
            <Sparkles size={14} />
            <Typography
              variant="caption"
              sx={{ color: 'inherit', fontWeight: 600, letterSpacing: '0.015em' }}
            >
              A smarter way to calculate
            </Typography>
          </Stack>

          <Typography
            component="h1"
            sx={{
              maxWidth: 660,
              fontSize: { xs: '2.7rem', sm: '3.55rem', md: '4.35rem' },
              lineHeight: { xs: 1.08, md: 1.04 },
              letterSpacing: '-0.065em',
              fontWeight: 650,
              color: 'text.primary',
            }}
          >
            Your calculations,
            <Box
              component="span"
              sx={{
                display: 'block',
                background:
                  theme.palette.mode === 'dark'
                    ? 'linear-gradient(95deg, #d5c7ff 4%, #9f82f4 52%, #75daca 100%)'
                    : 'linear-gradient(95deg, #6547bd 4%, #7654d5 52%, #087f71 100%)',
                backgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
              }}
            >
              powered by AI.
            </Box>
          </Typography>

          <Typography
            variant="body1"
            sx={{
              maxWidth: 470,
              mt: 2.3,
              color: 'text.secondary',
              lineHeight: 1.75,
              fontSize: { xs: 14, sm: 15 },
            }}
          >
            Ask naturally. Get precise calculations, clear explanations, and a
            conversation that keeps the context.
          </Typography>
        </Stack>

        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' },
            gap: 1.25,
            mt: { xs: 4.5, sm: 5.5 },
          }}
        >
          {suggestions.map(({ icon: Icon, prompt, detail, tint }, index) => (
            <Paper
              key={prompt}
              component={motion.div}
              initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                duration: shouldReduceMotion ? 0 : 0.42,
                delay: shouldReduceMotion ? 0 : 0.1 + index * 0.07,
                ease: 'easeOut',
              }}
              variant="outlined"
              sx={{
                minHeight: 92,
                p: 1.7,
                display: 'flex',
                alignItems: 'center',
                gap: 1.5,
                borderColor: 'divider',
                borderRadius: 3,
                bgcolor: 'background.paper',
              }}
            >
              <ButtonBase
                disabled={disabled || !onPrompt}
                onClick={() => onPrompt(prompt)}
                sx={{
                  width: '100%',
                  minHeight: 58,
                  p: 0.1,
                  display: 'flex',
                  justifyContent: 'flex-start',
                  gap: 1.5,
                  textAlign: 'left',
                  borderRadius: 2,
                  '&:focus-visible': {
                    outline: `2px solid ${theme.palette.primary.light}`,
                    outlineOffset: 3,
                  },
                }}
              >
                <Box
                  sx={{
                    display: 'grid',
                    flex: '0 0 auto',
                    placeItems: 'center',
                    width: 42,
                    height: 42,
                    borderRadius: 2,
                    color: tint,
                    bgcolor: `${tint}13`,
                  }}
                >
                  <Icon size={19} strokeWidth={1.8} />
                </Box>
                <Stack spacing={0.45} sx={{ minWidth: 0, flex: 1 }}>
                  <Typography
                    variant="body2"
                    sx={{
                      color: 'text.primary',
                      fontWeight: 560,
                      lineHeight: 1.45,
                    }}
                  >
                    {prompt}
                  </Typography>
                  <Typography
                    variant="caption"
                    sx={{ color: 'text.secondary', fontSize: 11 }}
                  >
                    {detail}
                  </Typography>
                </Stack>
              </ButtonBase>
            </Paper>
          ))}
        </Box>

        <Typography
          variant="caption"
          sx={{
            display: 'block',
            mt: 3.1,
            textAlign: 'center',
            color: 'text.secondary',
            opacity: 0.72,
            fontSize: 11,
          }}
        >
          Calculations are executed with dedicated math tools for accuracy.
        </Typography>
      </Box>
    </Box>
  )
}

export default WelcomeScreen
