import { useEffect, useMemo, useState } from 'react'
import { CssBaseline, ThemeProvider } from '@mui/material'
import { createAppTheme } from './theme.js'
import ThemeModeContext from './ThemeModeContext.js'

function AppThemeProvider({ children }) {
  const [mode, setMode] = useState(() =>
    localStorage.getItem('cortexcalc-theme-mode') === 'light' ? 'light' : 'dark',
  )
  const theme = useMemo(() => createAppTheme(mode), [mode])
  const contextValue = useMemo(
    () => ({
      mode,
      toggleMode: () =>
        setMode((currentMode) => (currentMode === 'dark' ? 'light' : 'dark')),
    }),
    [mode],
  )

  useEffect(() => {
    localStorage.setItem('cortexcalc-theme-mode', mode)
  }, [mode])

  return (
    <ThemeModeContext.Provider value={contextValue}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        {children}
      </ThemeProvider>
    </ThemeModeContext.Provider>
  )
}

export default AppThemeProvider
