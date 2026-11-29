import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Eye, EyeOff, Leaf, User, Mail, Phone, Lock, AlertCircle, Info } from 'lucide-react'
import { authApi, extractApiError } from '../../services/api'
import toast from 'react-hot-toast'
import clsx from 'clsx'

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name must be at least 2 characters').max(255),
  email: z.string().email('Please enter a valid email address'),
  phone: z.string().optional().refine(v => !v || /^\+[1-9]\d{6,14}$/.test(v), 'Phone must be in E.164 format (e.g. +919876543210)'),
  password: z.string()
    .min(8, 'Password must be at least 8 characters')
    .max(128)
    .regex(/[A-Z]/, 'Must contain at least one uppercase letter')
    .regex(/[a-z]/, 'Must contain at least one lowercase letter')
    .regex(/[0-9]/, 'Must contain at least one number'),
  password_confirm: z.string(),
  consent_communications: z.boolean().refine(v => v, 'You must consent to account communications'),
  consent_alerts: z.boolean(),
}).refine(d => d.password === d.password_confirm, {
  message: 'Passwords do not match',
  path: ['password_confirm'],
})

type RegisterForm = z.infer<typeof registerSchema>

function RegisterPage() {
  const navigate = useNavigate()
  const [showPassword, setShowPassword] = useState(false)
  const [apiError, setApiError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { consent_communications: false, consent_alerts: false },
  })

  const onSubmit = async (data: RegisterForm) => {
    setApiError(null)
    try {
      const resp = await authApi.register({
        full_name: data.full_name,
        email: data.email,
        phone: data.phone,
        password: data.password,
        password_confirm: data.password_confirm,
        consent_communications: data.consent_communications,
        consent_alerts: data.consent_alerts,
      })
      const { user_id } = resp.data
      toast.success('Account created! Please verify your email.')
      navigate(`/auth/verify-email?user_id=${user_id}`)
    } catch (err) {
      setApiError(extractApiError(err))
    }
  }

  return (
    <div className="min-h-screen bg-navy-950 flex items-center justify-center px-3 sm:px-4 py-8 sm:py-16">
      <div className="w-full max-w-md">
        <Link to="/" className="flex items-center gap-2 mb-8 sm:mb-10 w-fit">
          <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center">
            <Leaf className="w-4 h-4 text-white" strokeWidth={2.5} />
          </div>
          <span className="text-lg font-bold">AIRGUARD</span>
        </Link>

        <h1 className="text-xl sm:text-2xl font-bold text-white mb-1">Create your account</h1>
        <p className="text-slate-400 text-sm mb-6 sm:mb-8">Start monitoring air quality today</p>

        {apiError && (
          <div className="flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/20 rounded-xl mb-6" role="alert">
            <AlertCircle className="w-4 h-4 text-red-400 mt-0.5 flex-shrink-0" />
            <p className="text-red-400 text-sm">{apiError}</p>
          </div>
        )}

        <div className="glass-card p-4 sm:p-6">
          <div className="flex items-start gap-2 p-3 bg-brand-500/10 border border-brand-500/20 rounded-lg mb-6 text-xs text-brand-300">
            <Info className="w-3.5 h-3.5 mt-0.5 flex-shrink-0 text-brand-400" />
            <span>Your email address will be verified with a secure 6-digit one-time code.</span>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
            {/* Full name */}
            <div>
              <label htmlFor="full_name" className="input-label">Full name</label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="full_name" type="text" autoComplete="name"
                  className="input-field pl-10" placeholder="Tejas Sharma"
                  aria-invalid={!!errors.full_name}
                  {...register('full_name')} />
              </div>
              {errors.full_name && <p className="error-text">{errors.full_name.message}</p>}
            </div>

            {/* Email */}
            <div>
              <label htmlFor="reg-email" className="input-label">Email address</label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="reg-email" type="email" autoComplete="email"
                  className="input-field pl-10" placeholder="you@example.com"
                  aria-invalid={!!errors.email}
                  {...register('email')} />
              </div>
              {errors.email && <p className="error-text">{errors.email.message}</p>}
            </div>

            {/* Phone (Optional) */}
            <div>
              <label htmlFor="phone" className="input-label">
                Phone / Mobile number <span className="text-slate-500">(Optional)</span>
              </label>
              <div className="relative">
                <Phone className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="phone" type="tel" autoComplete="tel"
                  className="input-field pl-10" placeholder="+919876543210 (Optional)"
                  aria-invalid={!!errors.phone}
                  {...register('phone')} />
              </div>
              {errors.phone && <p className="error-text">{errors.phone.message}</p>}
            </div>

            {/* Password */}
            <div>
              <label htmlFor="reg-password" className="input-label">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="reg-password" type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  className="input-field pl-10 pr-10" placeholder="Min. 8 characters"
                  aria-invalid={!!errors.password}
                  {...register('password')} />
                <button type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}>
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.password && <p className="error-text">{errors.password.message}</p>}
            </div>

            {/* Confirm password */}
            <div>
              <label htmlFor="password_confirm" className="input-label">Confirm password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="password_confirm" type="password"
                  autoComplete="new-password"
                  className="input-field pl-10" placeholder="Re-enter password"
                  aria-invalid={!!errors.password_confirm}
                  {...register('password_confirm')} />
              </div>
              {errors.password_confirm && <p className="error-text">{errors.password_confirm.message}</p>}
            </div>

            {/* Consents */}
            <div className="space-y-3 pt-2">
              <label className="flex items-start gap-3 cursor-pointer group">
                <input type="checkbox" className="mt-0.5 accent-brand-500 w-4 h-4 cursor-pointer"
                  {...register('consent_communications')} />
                <span className="text-sm text-slate-400 group-hover:text-slate-300 transition-colors">
                  <span className="text-red-400">*</span> I consent to receive account-related communications
                  (verification codes, security alerts, password resets).
                </span>
              </label>
              {errors.consent_communications && (
                <p className="error-text">{errors.consent_communications.message}</p>
              )}

              <label className="flex items-start gap-3 cursor-pointer group">
                <input type="checkbox" className="mt-0.5 accent-brand-500 w-4 h-4 cursor-pointer"
                  {...register('consent_alerts')} />
                <span className="text-sm text-slate-400 group-hover:text-slate-300 transition-colors">
                  I want to receive air quality alerts and reports via email when AQI crosses my threshold.
                </span>
              </label>
            </div>

            <button type="submit" disabled={isSubmitting} className="btn-primary w-full">
              {isSubmitting ? (
                <span className="flex items-center justify-center gap-2">
                  <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Creating account…
                </span>
              ) : (
                'Create Account & Verify Email'
              )}
            </button>
          </form>
        </div>

        <p className="mt-6 text-center text-sm text-slate-500">
          Already have an account?{' '}
          <Link to="/auth/login" className="text-brand-400 hover:text-brand-300 font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}

export default RegisterPage
export { RegisterPage }
