import { useState } from 'react'
import {
  Alert,
  Box,
  Button,
  ButtonBase,
  CircularProgress,
  Divider,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Drawer,
  IconButton,
  Stack,
  TextField,
  Tooltip,
  Typography,
  useTheme,
} from '@mui/material'
import {
  Calculator,
  Clock3,
  Pencil,
  Plus,
  Settings2,
  Sparkles,
  Trash2,
} from 'lucide-react'

function Brand({ expanded }) {
  return (
    <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center', minWidth: 0 }}>
      <Box
        sx={{
          display: 'grid',
          flex: '0 0 auto',
          placeItems: 'center',
          width: 38,
          height: 38,
          borderRadius: '13px',
          color: '#fff',
          background: 'linear-gradient(145deg, #a88cff 0%, #735bd6 100%)',
          boxShadow: '0 6px 20px rgba(128, 99, 220, 0.28)',
        }}
      >
        <Sparkles size={19} strokeWidth={2.2} />
      </Box>
      {expanded && (
        <Box sx={{ minWidth: 0 }}>
          <Typography
            variant="subtitle1"
            sx={{ fontWeight: 700, letterSpacing: '-0.035em', lineHeight: 1.2 }}
          >
            CortexCalc
          </Typography>
          <Typography
            variant="caption"
            sx={{ color: 'text.secondary', letterSpacing: '0.02em' }}
          >
            THINK IN NUMBERS
          </Typography>
        </Box>
      )}
    </Stack>
  )
}

function Sidebar({
  expanded,
  mobile,
  mobileOpen,
  onClose,
  sessions,
  activeSessionId,
  isCreatingSession,
  createError,
  sessionLoadError,
  onRetrySessionLoads,
  deleteError,
  deletingSessionId,
  renameError,
  renamingSessionId,
  onNewSession,
  onSelectSession,
  onDeleteSession,
  onRenameSession,
}) {
  const theme = useTheme()
  const [sessionToDelete, setSessionToDelete] = useState(null)
  const [sessionToRename, setSessionToRename] = useState(null)
  const [renameDraft, setRenameDraft] = useState('')
  const width = mobile ? 'min(86vw, 292px)' : expanded ? 264 : 80
  const showLabels = mobile || expanded

  return (
    <Drawer
      anchor="left"
      variant={mobile ? 'temporary' : 'permanent'}
      open={mobile ? mobileOpen : true}
      onClose={onClose}
      ModalProps={{ keepMounted: true }}
      sx={{
        width,
        flexShrink: 0,
        '& .MuiDrawer-paper': {
          boxSizing: 'border-box',
          width,
          overflowX: 'hidden',
          borderRight: `1px solid ${theme.palette.divider}`,
          bgcolor: 'background.paper',
          transition: theme.transitions.create('width', {
            duration: theme.transitions.duration.standard,
          }),
        },
      }}
    >
      <Stack sx={{ height: '100%', px: showLabels ? 2 : 1.5, py: 2.25 }}>
        <Box sx={{ px: showLabels ? 0.75 : 0, minHeight: 48 }}>
          <Brand expanded={showLabels} />
        </Box>

        <Tooltip
          title={showLabels ? '' : 'New conversation'}
          placement="right"
          disableHoverListener={showLabels}
        >
          <span>
            <Button
              disabled={isCreatingSession}
              onClick={() => {
                onNewSession()
                if (mobile) onClose()
              }}
              fullWidth
              startIcon={
                isCreatingSession ? (
                  <CircularProgress size={16} color="inherit" />
                ) : (
                  <Plus size={17} />
                )
              }
              sx={{
                mt: 3.25,
                justifyContent: showLabels ? 'flex-start' : 'center',
                px: showLabels ? 1.5 : 0,
                color: 'text.primary',
                bgcolor: 'rgba(167, 139, 250, 0.12)',
                '&.Mui-disabled': {
                  color: 'text.secondary',
                  bgcolor: 'rgba(167, 139, 250, 0.08)',
                },
                '& .MuiButton-startIcon': {
                  mr: showLabels ? 1.1 : 0,
                  ml: 0,
                },
              }}
            >
              {showLabels
                ? isCreatingSession
                  ? 'Creating conversation…'
                  : 'New conversation'
                : null}
            </Button>
          </span>
        </Tooltip>

        <Stack
          direction="row"
          spacing={1.1}
          sx={{
            alignItems: 'center',
            mt: 4,
            mb: 1.2,
            px: showLabels ? 1 : 0,
            justifyContent: showLabels ? 'flex-start' : 'center',
          }}
        >
          <Clock3 size={15} color={theme.palette.text.secondary} />
          {showLabels && (
            <Typography
              variant="overline"
              sx={{
                color: 'text.secondary',
                fontSize: 10,
                letterSpacing: '0.12em',
                lineHeight: 1,
              }}
            >
              Recent
            </Typography>
          )}
        </Stack>

        <Stack
          spacing={0.45}
          sx={{
            flex: 1,
            minHeight: 0,
            overflowY: 'auto',
            pt: 1.1,
          }}
        >
          {sessions.length === 0 && isCreatingSession ? (
            <Stack
              direction="row"
              spacing={1}
              sx={{
                alignItems: 'center',
                justifyContent: showLabels ? 'flex-start' : 'center',
                px: showLabels ? 1 : 0,
                py: 1.5,
              }}
            >
              <CircularProgress size={15} />
              {showLabels && (
                <Typography variant="caption" color="text.secondary">
                  Starting a session…
                </Typography>
              )}
            </Stack>
          ) : sessions.length === 0 ? (
            <Typography
              variant="body2"
              sx={{
                px: showLabels ? 1 : 0,
                py: 1.5,
                color: 'text.secondary',
                opacity: 0.72,
                lineHeight: 1.65,
                textAlign: showLabels ? 'left' : 'center',
              }}
            >
              {showLabels ? (
                'Your conversations will appear here.'
              ) : (
                <Calculator size={17} />
              )}
            </Typography>
          ) : (
            sessions.map((item, index) => {
              const label =
                item.data?.title ||
                (item.data?.message_count
                  ? `Conversation ${sessions.length - index}`
                  : `New conversation ${sessions.length - index}`)
              const selected = item.id === activeSessionId
              const subtitle = item.isLoading
                ? 'Loading…'
                : item.error
                  ? 'Unavailable'
                  : item.data
                    ? `${item.data.message_count} ${
                        item.data.message_count === 1 ? 'message' : 'messages'
                      }`
                    : 'Conversation'

              return (
                <Stack
                  key={item.id}
                  direction="row"
                  sx={{
                    alignItems: 'center',
                    gap: 0.25,
                    borderRadius: 2,
                    bgcolor: selected ? 'rgba(167, 139, 250, 0.1)' : 'transparent',
                    '&:hover .session-rename, &:hover .session-delete': {
                      opacity: 1,
                    },
                  }}
                >
                  <Tooltip
                    title={showLabels ? '' : label}
                    placement="right"
                    disableHoverListener={showLabels}
                  >
                    <ButtonBase
                      onClick={() => {
                        onSelectSession(item.id)
                        if (mobile) onClose()
                      }}
                      aria-current={selected ? 'page' : undefined}
                      sx={{
                        display: 'flex',
                        flex: 1,
                        minWidth: 0,
                        justifyContent: showLabels ? 'flex-start' : 'center',
                        gap: 1.1,
                        px: showLabels ? 1 : 0,
                        py: 1,
                        borderRadius: 2,
                        color: selected ? 'text.primary' : 'text.secondary',
                        textAlign: 'left',
                      }}
                    >
                      <Calculator
                        size={16}
                        color={
                          selected
                            ? theme.palette.primary.light
                            : theme.palette.text.secondary
                        }
                      />
                      {showLabels && (
                        <Stack
                          spacing={0.2}
                          sx={{ minWidth: 0, alignItems: 'flex-start' }}
                        >
                          <Typography
                            variant="body2"
                            noWrap
                            sx={{ maxWidth: '100%', fontSize: 12.5 }}
                          >
                            {label}
                          </Typography>
                          <Typography
                            variant="caption"
                            noWrap
                            sx={{ color: 'text.secondary', fontSize: 10.5 }}
                          >
                            {subtitle}
                          </Typography>
                        </Stack>
                      )}
                    </ButtonBase>
                  </Tooltip>
                  <Tooltip title={`Rename ${label}`}>
                    <span>
                      <IconButton
                        className="session-rename"
                        aria-label={`Rename ${label}`}
                        disabled={renamingSessionId === item.id}
                        onClick={() => {
                          setSessionToRename({ id: item.id, label })
                          setRenameDraft(label)
                        }}
                        size="small"
                        sx={{
                          width: 30,
                          height: 30,
                          color: 'text.secondary',
                          opacity: { xs: 1, md: 0 },
                          transition: 'opacity 120ms ease',
                          '&:focus-visible': { opacity: 1 },
                          '&.Mui-disabled': { opacity: 0.45 },
                        }}
                      >
                        <Pencil size={14} />
                      </IconButton>
                    </span>
                  </Tooltip>
                  <Tooltip title={`Delete ${label}`}>
                    <span>
                      <IconButton
                        className="session-delete"
                        aria-label={`Delete ${label}`}
                        disabled={deletingSessionId === item.id}
                        onClick={() => setSessionToDelete({ id: item.id, label })}
                        size="small"
                        sx={{
                          width: 30,
                          height: 30,
                          mr: 0.35,
                          color: 'text.secondary',
                          opacity: { xs: 1, md: 0 },
                          transition: 'opacity 120ms ease',
                          '&:focus-visible': { opacity: 1 },
                          '&.Mui-disabled': { opacity: 0.45 },
                        }}
                      >
                        {deletingSessionId === item.id ? (
                          <CircularProgress size={14} />
                        ) : (
                          <Trash2 size={14} />
                        )}
                      </IconButton>
                    </span>
                  </Tooltip>
                </Stack>
              )
            })
          )}
        </Stack>

        {createError && (
          <Alert
            severity="error"
            action={
              <Button
                color="inherit"
                size="small"
                onClick={onNewSession}
                disabled={isCreatingSession}
              >
                Retry
              </Button>
            }
            sx={{ mb: 1, py: 0, '& .MuiAlert-message': { fontSize: 11 } }}
          >
            {createError}
          </Alert>
        )}
        {sessionLoadError && (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" onClick={onRetrySessionLoads}>
                Retry
              </Button>
            }
            sx={{ mb: 1, py: 0, '& .MuiAlert-message': { fontSize: 11 } }}
          >
            {sessionLoadError}
          </Alert>
        )}
        {deleteError && (
          <Alert
            severity="error"
            sx={{ mb: 1, py: 0, '& .MuiAlert-message': { fontSize: 11 } }}
          >
            {deleteError}
          </Alert>
        )}

        <Divider sx={{ mb: 1.5 }} />
        <Stack
          direction="row"
          sx={{
            alignItems: 'center',
            justifyContent: showLabels ? 'space-between' : 'center',
            px: showLabels ? 0.4 : 0,
          }}
        >
          {showLabels && (
            <Stack spacing={0.3}>
              <Typography
                variant="caption"
                sx={{ color: 'text.primary', fontWeight: 600 }}
              >
                Anonymous session
              </Typography>
              <Typography
                variant="caption"
                sx={{ color: 'text.secondary', fontSize: 10.5 }}
              >
                No account required
              </Typography>
            </Stack>
          )}
          <Tooltip title="Settings (coming soon)" placement="right">
            <span>
              <IconButton
                aria-label="Settings (coming soon)"
                disabled
                size="small"
                sx={{ color: 'text.secondary' }}
              >
                <Settings2 size={17} />
              </IconButton>
            </span>
          </Tooltip>
        </Stack>
      </Stack>

      <Dialog
        open={sessionToRename !== null}
        onClose={() => {
          if (renamingSessionId === null) setSessionToRename(null)
        }}
        aria-labelledby="rename-session-title"
      >
        <DialogTitle id="rename-session-title">Rename conversation</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            label="Conversation name"
            value={renameDraft}
            onChange={(event) => setRenameDraft(event.target.value)}
            slotProps={{ htmlInput: { maxLength: 80 } }}
            sx={{ mt: 1, minWidth: { xs: 240, sm: 360 } }}
          />
          {renameError && (
            <Typography role="alert" variant="body2" color="error" sx={{ mt: 1.5 }}>
              {renameError}
            </Typography>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5 }}>
          <Button
            onClick={() => setSessionToRename(null)}
            disabled={renamingSessionId !== null}
          >
            Cancel
          </Button>
          <Button
            variant="contained"
            disabled={
              renamingSessionId !== null ||
              !renameDraft.trim() ||
              renameDraft.trim() === sessionToRename?.label
            }
            onClick={() => {
              if (sessionToRename) {
                onRenameSession(sessionToRename.id, renameDraft.trim(), {
                  onSuccess: () => setSessionToRename(null),
                })
              }
            }}
          >
            {renamingSessionId !== null ? 'Saving…' : 'Save'}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog
        open={sessionToDelete !== null}
        onClose={() => setSessionToDelete(null)}
        aria-labelledby="delete-session-title"
        aria-describedby="delete-session-description"
      >
        <DialogTitle id="delete-session-title">Delete conversation?</DialogTitle>
        <DialogContent>
          <DialogContentText id="delete-session-description">
            {sessionToDelete
              ? `“${sessionToDelete.label}” and its saved history will be permanently deleted.`
              : ''}
          </DialogContentText>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5 }}>
          <Button onClick={() => setSessionToDelete(null)}>Cancel</Button>
          <Button
            color="error"
            variant="contained"
            disabled={deletingSessionId !== null}
            onClick={() => {
              if (sessionToDelete) onDeleteSession(sessionToDelete.id)
              setSessionToDelete(null)
            }}
          >
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Drawer>
  )
}

export default Sidebar
