import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Mail, Leaf, AlertCircle, CheckCircle } from 'lucide-react'
import { authApi, extractApiError } from '../../services/api'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'

const schema = z.object({ email: z.string().email('Please enter a valid email address') })
type Form = z.infer<typeof schema>

export default function ForgotPasswordPage() {
  const [submitted, setSubmitted] = useState(false)
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({
    resolver: zodResolver(schema),
  })

  const onSubmit = async (data: Form) => {
    // Always show success to prevent enumeration
    await authApi.forgotPassword(data.email).catch(() => {})
    setSubmitted(true)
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
          {submitted ? (
            <div className="text-center">
              <CheckCircle className="w-12 h-12 text-brand-400 mx-auto mb-4" />
              <h2 className="text-xl font-bold text-white mb-3">Check Your Email</h2>
              <p className="text-slate-400 text-sm mb-6">
                If an account exists with that email, we've sent a password reset link.
                Check your inbox and spam folder.
              </p>
              <Link to="/auth/login" className="btn-secondary w-full text-center block">
                Back to Sign In
              </Link>
            </div>
          ) : (
            <>
              <div className="text-center mb-8">
                <div className="w-14 h-14 bg-brand-500/10 border border-brand-500/20 rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <Mail className="w-7 h-7 text-brand-400" />
                </div>
                <h1 className="text-xl font-bold text-white mb-2">Reset Password</h1>
                <p className="text-slate-400 text-sm">
                  Enter your email address and we'll send a reset link.
                </p>
              </div>

              <form onSubmit={handleSubmit(onSubmit)} noValidate>
                <label htmlFor="fp-email" className="input-label">Email address</label>
                <input id="fp-email" type="email" autoComplete="email"
                  className="input-field mb-1" placeholder="you@example.com"
                  {...register('email')} />
                {errors.email && <p className="error-text mb-4">{errors.email.message}</p>}

                <button type="submit" disabled={isSubmitting} className="btn-primary w-full mt-4">
                  {isSubmitting ? 'Sending…' : 'Send Reset Link'}
                </button>
              </form>

              <p className="mt-6 text-center text-sm text-slate-500">
                <Link to="/auth/login" className="text-brand-400 hover:text-brand-300">
                  Back to Sign In
                </Link>
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
