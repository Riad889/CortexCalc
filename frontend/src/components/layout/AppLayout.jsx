import { useState } from 'react'
import {
  Box,
  IconButton,
  Stack,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material'
import {
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldCheck,
  Sun,
} from 'lucide-react'
import Sidebar from '../sidebar/Sidebar.jsx'
import useAppThemeMode from '../../theme/useAppThemeMode.js'

function AppLayout({ children, sessionState }) {
  const theme = useTheme()
  const { mode, toggleMode } = useAppThemeMode()
  const isMobile = useMediaQuery(theme.breakpoints.down('md'))
  const [sidebarExpanded, setSidebarExpanded] = useState(true)
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false)

  const toggleSidebar = () => {
    setSidebarExpanded((expanded) => !expanded)
  }

  return (
    <Box sx={{ display: 'flex', height: '100vh', width: '100%', overflow: 'hidden' }}>
      <Sidebar
        expanded={sidebarExpanded}
        mobile={isMobile}
        mobileOpen={mobileDrawerOpen}
        onClose={() => setMobileDrawerOpen(false)}
        sessions={sessionState.sessions}
        activeSessionId={sessionState.activeSessionId}
        isCreatingSession={sessionState.isCreatingSession}
        createError={sessionState.createError}
        sessionLoadError={sessionState.sessionLoadError}
        deleteError={sessionState.deleteError}
        deletingSessionId={sessionState.deletingSessionId}
        onNewSession={sessionState.createNewSession}
        onSelectSession={sessionState.selectSession}
        onDeleteSession={sessionState.deleteSession}
        renameError={sessionState.renameError}
        renamingSessionId={sessionState.renamingSessionId}
        onRenameSession={sessionState.renameSession}
        onRetrySessionLoads={sessionState.retrySessionLoads}
      />

      <Box
        component="main"
        sx={{
          display: 'flex',
          flex: 1,
          flexDirection: 'column',
          minWidth: 0,
          minHeight: 0,
        }}
      >
        <Stack
          component="header"
          direction="row"
          sx={{
            alignItems: 'center',
            justifyContent: 'space-between',
            height: 72,
            px: { xs: 2, sm: 3.5, lg: 5 },
            borderBottom: `1px solid ${theme.palette.divider}`,
          }}
        >
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
            <Tooltip
              title={
                isMobile
                  ? 'Open menu'
                  : sidebarExpanded
                    ? 'Collapse sidebar'
                    : 'Expand sidebar'
              }
            >
              <IconButton
                aria-label={isMobile ? 'Open navigation menu' : 'Toggle sidebar'}
                onClick={isMobile ? () => setMobileDrawerOpen(true) : toggleSidebar}
                size="small"
                sx={{
                  color: 'text.secondary',
                  border: `1px solid ${theme.palette.divider}`,
                  width: 38,
                  height: 38,
                }}
              >
                {isMobile ? (
                  <Menu size={18} />
                ) : sidebarExpanded ? (
                  <PanelLeftClose size={18} />
                ) : (
                  <PanelLeftOpen size={18} />
                )}
              </IconButton>
            </Tooltip>
            <Typography
              variant="body2"
              sx={{ color: 'text.secondary', fontWeight: 550 }}
            >
              Workspace
            </Typography>
          </Stack>

          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <Stack
              direction="row"
              spacing={0.9}
              sx={{
                alignItems: 'center',
                px: 1.4,
                py: 0.75,
                borderRadius: 20,
                border: `1px solid ${theme.palette.divider}`,
                bgcolor: 'action.hover',
              }}
            >
              <ShieldCheck size={14} color={theme.palette.secondary.main} />
              <Typography
                variant="caption"
                sx={{ color: 'text.secondary', fontWeight: 550 }}
              >
                Anonymous workspace
              </Typography>
            </Stack>
            <Tooltip title={`Switch to ${mode === 'dark' ? 'light' : 'dark'} theme`}>
              <IconButton
                aria-label={`Switch to ${mode === 'dark' ? 'light' : 'dark'} theme`}
                onClick={toggleMode}
                sx={{
                  color: 'text.secondary',
                  border: `1px solid ${theme.palette.divider}`,
                }}
              >
                {mode === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
              </IconButton>
            </Tooltip>
          </Stack>
        </Stack>

        <Box sx={{ display: 'flex', flex: 1, minHeight: 0 }}>{children}</Box>
      </Box>
    </Box>
  )
}

export default AppLayout
