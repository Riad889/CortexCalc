import { useContext } from 'react'
import ThemeModeContext from './ThemeModeContext.js'

function useAppThemeMode() {
  const context = useContext(ThemeModeContext)
  if (!context) {
    throw new Error('useAppThemeMode must be used within AppThemeProvider.')
  }
  return context
}

export default useAppThemeMode
