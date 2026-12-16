import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { useTheme } from '@mui/material'
import AppThemeProvider from './AppThemeProvider.jsx'
import useAppThemeMode from './useAppThemeMode.js'

afterEach(() => {
  cleanup()
  localStorage.clear()
})

function ThemeProbe() {
  const theme = useTheme()
  const { mode, toggleMode } = useAppThemeMode()

  return (
    <>
      <div data-testid="theme-mode">{theme.palette.mode}</div>
      <button onClick={toggleMode}>Toggle theme</button>
      <span>{mode}</span>
    </>
  )
}

describe('AppThemeProvider', () => {
  it('switches themes and persists the selection', async () => {
    localStorage.setItem('cortexcalc-theme-mode', 'dark')
    render(
      <AppThemeProvider>
        <ThemeProbe />
      </AppThemeProvider>,
    )

    expect(screen.getByTestId('theme-mode').textContent).toBe('dark')
    fireEvent.click(screen.getByRole('button', { name: 'Toggle theme' }))

    await waitFor(() => {
      expect(screen.getByTestId('theme-mode').textContent).toBe('light')
      expect(localStorage.getItem('cortexcalc-theme-mode')).toBe('light')
    })
  })

  it('uses the saved light theme on startup', () => {
    localStorage.setItem('cortexcalc-theme-mode', 'light')
    render(
      <AppThemeProvider>
        <ThemeProbe />
      </AppThemeProvider>,
    )

    expect(screen.getByTestId('theme-mode').textContent).toBe('light')
  })
})
