import { ThemeProvider } from './contexts/ThemeContext'
import { Login } from './pages/Login'

function App() {
  return (
    <ThemeProvider>
      <Login />
    </ThemeProvider>
  )
}

export default App
