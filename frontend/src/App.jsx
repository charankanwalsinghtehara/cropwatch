import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import LandingPage from './pages/LandingPage'
import AuthPages from './pages/AuthPages'
import FarmerApp from './pages/FarmerApp'

export default function App() {
  const auth = useAuth()
  if (auth.loading) return <div className="app-loading"><div className="loader" /><span>Loading CropWatch</span></div>

  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<AuthPages mode="login" />} />
      <Route path="/signup" element={<AuthPages mode="signup" />} />
      <Route path="/forgot-password" element={<AuthPages mode="forgot" />} />
      <Route path="/app/*" element={auth.authenticated ? <FarmerApp /> : <Navigate to="/login" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
