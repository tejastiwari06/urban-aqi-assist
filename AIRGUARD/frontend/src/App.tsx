import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './app/AuthContext'
import { Suspense, lazy } from 'react'
import LoadingScreen from './components/ui/LoadingScreen'

// Lazy load pages for code splitting
const LandingPage = lazy(() => import('./features/landing/LandingPage'))
const LoginPage = lazy(() => import('./features/auth/LoginPage'))
const RegisterPage = lazy(() => import('./features/auth/RegisterPage'))
const VerifyEmailPage = lazy(() => import('./features/auth/VerifyEmailPage'))
const VerifyPhonePage = lazy(() => import('./features/auth/VerifyPhonePage'))
const ForgotPasswordPage = lazy(() => import('./features/auth/ForgotPasswordPage'))
const ResetPasswordPage = lazy(() => import('./features/auth/ResetPasswordPage'))
const DashboardPage = lazy(() => import('./features/dashboard/DashboardPage'))
const MapPage = lazy(() => import('./features/maps/MapPage'))
const AlertsPage = lazy(() => import('./features/alerts/AlertsPage'))
const AnalyticsPage = lazy(() => import('./features/analytics/AnalyticsPage'))
const HealthPage = lazy(() => import('./features/health-advisor/HealthPage'))
const SettingsPage = lazy(() => import('./features/settings/SettingsPage'))
const AppLayout = lazy(() => import('./components/layout/AppLayout'))
const NotFoundPage = lazy(() => import('./components/ui/NotFoundPage'))
const OfflinePage = lazy(() => import('./components/ui/OfflinePage'))

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()
  if (isLoading) return <LoadingScreen />
  if (!isAuthenticated) return <Navigate to="/auth/login" replace />
  return <>{children}</>
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()
  if (isLoading) return <LoadingScreen />
  if (isAuthenticated) return <Navigate to="/dashboard" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <AuthProvider>
      <Suspense fallback={<LoadingScreen />}>
        <Routes>
          {/* Public routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/offline" element={<OfflinePage />} />

          {/* Auth routes */}
          <Route path="/auth">
            <Route
              path="login"
              element={<PublicRoute><LoginPage /></PublicRoute>}
            />
            <Route
              path="register"
              element={<PublicRoute><RegisterPage /></PublicRoute>}
            />
            <Route path="verify-email" element={<VerifyEmailPage />} />
            <Route path="verify-phone" element={<VerifyPhonePage />} />
            <Route path="forgot-password" element={<ForgotPasswordPage />} />
            <Route path="reset-password" element={<ResetPasswordPage />} />
          </Route>

          {/* Protected app routes */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <AppLayout />
              </ProtectedRoute>
            }
          >
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="map" element={<MapPage />} />
            <Route path="alerts" element={<AlertsPage />} />
            <Route path="analytics" element={<AnalyticsPage />} />
            <Route path="health" element={<HealthPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AuthProvider>
  )
}
