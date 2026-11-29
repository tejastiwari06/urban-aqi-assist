import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Lock, Leaf, Eye, EyeOff, CheckCircle } from 'lucide-react'
import { authApi, extractApiError } from '../../services/api'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'

const schema = z.object({
  new_password: z.string().min(8, 'At least 8 characters').max(128),
  new_password_confirm: z.string(),
}).refine(d => d.new_password === d.new_password_confirm, {
  message: 'Passwords do not match', path: ['new_password_confirm'],
})
type Form = z.infer<typeof schema>

export default function ResetPasswordPage() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const navigate = useNavigate()
  const [showPw, setShowPw] = useState(false)
  const [apiError, setApiError] = useState<string | null>(null)

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({
    resolver: zodResolver(schema),
  })

  const onSubmit = async (data: Form) => {
    setApiError(null)
    try {
      await authApi.resetPassword(token, data.new_password, data.new_password_confirm)
      toast.success('Password reset successfully!')
      navigate('/auth/login')
    } catch (err) {
      setApiError(extractApiError(err))
    }
  }

  if (!token) {
    return (
      <div className="min-h-screen bg-navy-950 flex items-center justify-center px-4">
        <div className="text-center">
          <p className="text-red-400 mb-4">Invalid or missing reset token.</p>
          <Link to="/auth/forgot-password" className="btn-primary">Request New Link</Link>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-navy-950 flex items-center justify-center px-3 sm:px-4 py-8 sm:py-16">
      <div className="w-full max-w-sm">
        <Link to="/" className="flex items-center gap-2 mb-8 sm:mb-10 w-fit">
          <div className="w-8 h-8 bg-brand-500 rounded-lg flex items-center justify-center">
            <Leaf className="w-4 h-4 text-white" strokeWidth={2.5} />
          </div>
          <span className="text-lg font-bold">AIRGUARD</span>
        </Link>

        <div className="glass-card p-5 sm:p-8">
          <div className="text-center mb-8">
            <div className="w-14 h-14 bg-brand-500/10 border border-brand-500/20 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Lock className="w-7 h-7 text-brand-400" />
            </div>
            <h1 className="text-xl font-bold text-white mb-2">Set New Password</h1>
            <p className="text-slate-400 text-sm">Choose a strong password for your account.</p>
          </div>

          {apiError && (
            <div className="p-3 bg-red-500/10 border border-red-500/20 rounded-lg mb-4 text-red-400 text-sm" role="alert">
              {apiError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
            <div>
              <label htmlFor="new_password" className="input-label">New password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="new_password" type={showPw ? 'text' : 'password'}
                  autoComplete="new-password" className="input-field pl-10 pr-10"
                  placeholder="Min. 8 characters" {...register('new_password')} />
                <button type="button" onClick={() => setShowPw(!showPw)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300">
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.new_password && <p className="error-text">{errors.new_password.message}</p>}
            </div>

            <div>
              <label htmlFor="new_password_confirm" className="input-label">Confirm password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input id="new_password_confirm" type="password"
                  autoComplete="new-password" className="input-field pl-10"
                  placeholder="Re-enter password" {...register('new_password_confirm')} />
              </div>
              {errors.new_password_confirm && (
                <p className="error-text">{errors.new_password_confirm.message}</p>
              )}
            </div>

            <button type="submit" disabled={isSubmitting} className="btn-primary w-full">
              {isSubmitting ? 'Updating…' : 'Reset Password'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
