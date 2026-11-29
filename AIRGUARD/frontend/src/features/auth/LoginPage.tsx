import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Eye, EyeOff, Leaf, Mail, Lock, AlertCircle } from 'lucide-react'
import { useAuth } from '../../app/AuthContext'
import { authApi, extractApiError, setAccessToken } from '../../services/api'
import toast from 'react-hot-toast'

const loginSchema = z.object({
  email: z.string().min(1, 'Email is required').email('Please enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
})

type LoginForm = z.infer<typeof loginSchema>

function LoginPage() {
  const navigate = useNavigate()
  const { login } = useAuth()
  const [showPassword, setShowPassword] = useState(false)
  const [apiError, setApiError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  })

  const onSubmit = async (data: LoginForm) => {
    setApiError(null)
    try {
      const resp = await authApi.login(data.email, data.password)
      const { access_token, user } = resp.data
      setAccessToken(access_token)
      login(access_token, user)
      toast.success(`Welcome back, ${user.full_name.split(' ')[0]}!`)

      if (!user.is_email_verified) {
        navigate(`/auth/verify-email?user_id=${user.id}`)
      } else {
        navigate('/dashboard')
      }
    } catch (err) {
      const message = extractApiError(err)
      setApiError(message)
    }
  }

  return (
    <div className="min-h-screen bg-navy-950 flex">
      {/* Left panel: form */}
      <div className="flex-1 flex items-center justify-center px-4 py-8 sm:py-16">
        <div className="w-full max-w-sm">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2 mb-8 sm:mb-10 w-fit">
            <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center">
              <Leaf className="w-4 h-4 text-white" strokeWidth={2.5} />
            </div>
            <span className="text-lg font-bold">AIRGUARD</span>
          </Link>

          <h1 className="text-xl sm:text-2xl font-bold text-white mb-1">Welcome back</h1>
          <p className="text-slate-400 text-sm mb-6 sm:mb-8">Sign in to your account</p>

          {apiError && (
            <div
              className="flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/20 rounded-xl mb-6"
              role="alert"
            >
              <AlertCircle className="w-4 h-4 text-red-400 mt-0.5 flex-shrink-0" />
              <p className="text-red-400 text-sm">{apiError}</p>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} noValidate>
            <div className="space-y-5">
              {/* Email */}
              <div>
                <label htmlFor="email" className="input-label">
                  Email address
                </label>
                <div className="relative">
                  <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    className="input-field pl-10"
                    placeholder="you@example.com"
                    aria-invalid={!!errors.email}
                    aria-describedby={errors.email ? 'email-error' : undefined}
                    {...register('email')}
                  />
                </div>
                {errors.email && (
                  <p id="email-error" className="error-text" role="alert">{errors.email.message}</p>
                )}
              </div>

              {/* Password */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label htmlFor="password" className="input-label mb-0">
                    Password
                  </label>
                  <Link
                    to="/auth/forgot-password"
                    className="text-xs text-brand-400 hover:text-brand-300"
                  >
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    id="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    className="input-field pl-10 pr-10"
                    placeholder="••••••••"
                    aria-invalid={!!errors.password}
                    aria-describedby={errors.password ? 'password-error' : undefined}
                    {...register('password')}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
                {errors.password && (
                  <p id="password-error" className="error-text" role="alert">{errors.password.message}</p>
                )}
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="btn-primary w-full"
              >
                {isSubmitting ? (
                  <span className="flex items-center justify-center gap-2">
                    <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Signing in…
                  </span>
                ) : (
                  'Sign In'
                )}
              </button>
            </div>
          </form>

          <p className="mt-8 text-center text-sm text-slate-500">
            Don't have an account?{' '}
            <Link to="/auth/register" className="text-brand-400 hover:text-brand-300 font-medium">
              Create one
            </Link>
          </p>
        </div>
      </div>

      {/* Right panel: branding (desktop only) */}
      <div className="hidden lg:flex flex-1 items-center justify-center bg-navy-900 border-l border-white/[0.06] p-12">
        <div className="max-w-sm text-center">
          <div className="w-20 h-20 bg-brand-500/10 border border-brand-500/20 rounded-3xl flex items-center justify-center mx-auto mb-8">
            <Leaf className="w-10 h-10 text-brand-400" />
          </div>
          <h2 className="text-2xl font-bold text-white mb-4">
            Breathe Safe. Live Healthier.
          </h2>
          <p className="text-slate-400 leading-relaxed">
            AIRGUARD monitors real air quality data and alerts you when pollution levels
            reach your configured threshold — before you step outside.
          </p>
          <div className="mt-8 space-y-3">
            {['Real AQI from verified providers', 'Email & SMS alerts', 'Works offline', 'Privacy first'].map(f => (
              <div key={f} className="flex items-center gap-3 text-sm text-slate-400 text-left">
                <div className="w-1.5 h-1.5 bg-brand-500 rounded-full flex-shrink-0" />
                {f}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default LoginPage
export { LoginPage }
