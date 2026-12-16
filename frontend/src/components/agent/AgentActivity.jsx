import { AlertCircle, CheckCircle2, Wrench } from 'lucide-react'
import {
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Typography,
  useTheme,
} from '@mui/material'
import { motion, useReducedMotion } from 'framer-motion'

const statusDetails = {
  pending: { label: 'Pending', color: 'default' },
  running: { label: 'Running', color: 'primary' },
  completed: { label: 'Completed', color: 'success' },
  failed: { label: 'Failed', color: 'error' },
}

function StatusIcon({ status }) {
  if (status === 'running') {
    return <CircularProgress size={14} thickness={5} />
  }
  if (status === 'completed') {
    return <CheckCircle2 size={14} />
  }
  if (status === 'failed') {
    return <AlertCircle size={14} />
  }
  return <Wrench size={14} />
}

function AgentActivity({ activities }) {
  const shouldReduceMotion = useReducedMotion()
  const theme = useTheme()
  if (activities.length === 0) {
    return null
  }

  return (
    <Stack
      role="list"
      aria-label="Calculator tool activity"
      spacing={1}
      sx={{ width: '100%', maxWidth: 850, mx: 'auto' }}
    >
      {activities.map((activity) => {
        const status = statusDetails[activity.status] ?? statusDetails.pending
        return (
          <Paper
            component={motion.div}
            key={activity.tool_call_id}
            role="listitem"
            initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: shouldReduceMotion ? 0 : 0.2 }}
            variant="outlined"
            sx={{
              px: 1.6,
              py: 1.3,
              borderRadius: 2.5,
              borderColor: 'divider',
              bgcolor: 'action.hover',
            }}
          >
            <Stack
              direction="row"
              sx={{ alignItems: 'center', justifyContent: 'space-between', gap: 1 }}
            >
              <Stack
                direction="row"
                spacing={1}
                sx={{ alignItems: 'center', minWidth: 0, flex: 1 }}
              >
                <Wrench size={14} color={theme.palette.primary.light} />
                <Typography
                  component="code"
                  variant="body2"
                  sx={{
                    fontWeight: 700,
                    color: 'text.primary',
                    overflowWrap: 'anywhere',
                  }}
                >
                  {activity.tool_name}
                </Typography>
                <Chip
                  size="small"
                  color={status.color}
                  icon={<StatusIcon status={activity.status} />}
                  label={status.label}
                  sx={{ height: 24, fontSize: 11, flexShrink: 0 }}
                />
              </Stack>
              {activity.status === 'completed' && activity.result !== undefined && (
                <Typography
                  variant="caption"
                  sx={{
                    color: 'success.light',
                    fontWeight: 650,
                    whiteSpace: 'nowrap',
                    flexShrink: 0,
                  }}
                >
                  {String(activity.result)}
                </Typography>
              )}
            </Stack>
          </Paper>
        )
      })}
    </Stack>
  )
}

export default AgentActivity
