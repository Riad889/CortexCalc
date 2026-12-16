import { alpha, createTheme } from '@mui/material/styles'

export function createAppTheme(mode) {
  const isDark = mode === 'dark'
  const primary = isDark
    ? {
        main: '#a78bfa',
        light: '#c4b5fd',
        dark: '#8064df',
        contrastText: '#171322',
      }
    : {
        main: '#7654d5',
        light: '#6744c5',
        dark: '#5d3eb0',
        contrastText: '#ffffff',
      }
  const background = isDark
    ? { default: '#0b0b12', paper: '#12121b' }
    : { default: '#f7f6fb', paper: '#ffffff' }
  const text = isDark
    ? { primary: '#f4f2fb', secondary: '#a4a1b4' }
    : { primary: '#201d2b', secondary: '#625e70' }

  return createTheme({
    palette: {
      mode,
      primary,
      secondary: { main: isDark ? '#6ee7d2' : '#087f71' },
      background,
      text,
      divider: alpha(isDark ? '#d8d5e8' : '#393346', isDark ? 0.09 : 0.14),
      success: { main: isDark ? '#63d7b4' : '#167451' },
      error: { main: isDark ? '#ff7d91' : '#b42343' },
    },
    shape: {
      borderRadius: 16,
    },
    typography: {
      fontFamily:
        'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      button: {
        fontWeight: 600,
        textTransform: 'none',
      },
      h1: {
        fontWeight: 650,
        letterSpacing: '-0.055em',
      },
      h2: {
        fontWeight: 600,
        letterSpacing: '-0.035em',
      },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          html: {
            minWidth: 320,
            minHeight: '100%',
            colorScheme: mode,
            backgroundColor: background.default,
            scrollbarColor: `${alpha(primary.main, 0.48)} ${background.default}`,
            scrollbarWidth: 'thin',
          },
          body: {
            minWidth: 320,
            minHeight: '100vh',
            background: isDark
              ? 'radial-gradient(ellipse at 70% 8%, rgba(116, 87, 190, 0.13), transparent 34%), #0b0b12'
              : background.default,
          },
          '#root': {
            minHeight: '100vh',
          },
          '*': {
            scrollbarColor: `${alpha(primary.main, 0.48)} ${background.default}`,
            scrollbarWidth: 'thin',
          },
          '::-webkit-scrollbar': {
            width: 9,
            height: 9,
          },
          '::-webkit-scrollbar-track': {
            background: background.default,
          },
          '::-webkit-scrollbar-thumb': {
            backgroundColor: alpha(primary.main, 0.42),
            border: `2px solid ${background.default}`,
            borderRadius: 99,
          },
          '::-webkit-scrollbar-thumb:hover': {
            backgroundColor: alpha(primary.main, 0.68),
          },
          '::selection': {
            color: isDark ? '#f4f2fb' : '#201d2b',
            background: alpha(primary.main, 0.3),
          },
        },
      },
      MuiButton: {
        defaultProps: {
          disableElevation: true,
        },
        styleOverrides: {
          root: {
            borderRadius: 12,
            minHeight: 42,
          },
        },
      },
      MuiIconButton: {
        styleOverrides: {
          root: {
            borderRadius: 12,
          },
        },
      },
      MuiPaper: {
        styleOverrides: {
          root: {
            backgroundImage: 'none',
          },
        },
      },
    },
  })
}
