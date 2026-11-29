import { useState, useRef, KeyboardEvent, useEffect } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Phone, Leaf, AlertCircle, RefreshCw, CheckCircle } from 'lucide-react'
import { authApi, extractApiError } from '../../services/api'
import toast from 'react-hot-toast'
import { useAuth } from '../../app/AuthContext'
import clsx from 'clsx'

function OTPInput({
  value,
  onChange,
  disabled,
}: {
  value: string
  onChange: (v: string) => void
  disabled?: boolean
}) {
  const inputs = useRef<(HTMLInputElement | null)[]>([])

  const handleInput = (index: number, v: string) => {
    if (!/^\d*$/.test(v)) return
    const digits = value.split('')
    digits[index] = v.slice(-1)
    const newVal = digits.join('')
    onChange(newVal.padEnd(6, '').slice(0, 6))
    if (v && index < 5) inputs.current[index + 1]?.focus()
  }

  const handleKeyDown = (index: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !value[index] && index > 0) {
      inputs.current[index - 1]?.focus()
    }
  }

  return (
    <div className="flex gap-1.5 sm:gap-3 justify-center" role="group" aria-label="6-digit OTP code">
      {[0,1,2,3,4,5].map(i => (
        <input
          key={i}
          ref={el => { inputs.current[i] = el }}
          type="text"
          inputMode="numeric"
          maxLength={1}
          value={value[i] || ''}
          onChange={e => handleInput(i, e.target.value)}
          onKeyDown={e => handleKeyDown(i, e)}
          disabled={disabled}
          aria-label={`Digit ${i + 1} of 6`}
          className={clsx(
            'w-10 h-12 sm:w-12 sm:h-14 text-center text-lg sm:text-xl font-bold rounded-lg sm:rounded-xl border transition-all',
            'bg-white/5 text-white focus:outline-none',
            value[i]
              ? 'border-brand-500 bg-brand-500/10'
              : 'border-white/10 focus:border-brand-500/50',
            disabled && 'opacity-50 cursor-not-allowed',
          )}
        />
      ))}
    </div>
  )
}

export default function VerifyPhonePage() {
  const [params] = useSearchParams()
  const userId = params.get('user_id') || ''
  const navigate = useNavigate()
  const { login, refreshUser } = useAuth()

  const [otp, setOtp] = useState('')
  const [isVerifying, setIsVerifying] = useState(false)
  const [isResending, setIsResending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)
  const [cooldown, setCooldown] = useState(0)

  useEffect(() => {
    if (!userId) navigate('/auth/login')
  }, [userId, navigate])

  useEffect(() => {
    if (cooldown <= 0) return
    const timer = setTimeout(() => setCooldown(c => c - 1), 1000)
    return () => clearTimeout(timer)
  }, [cooldown])

  const handleVerify = async () => {
    if (otp.length !== 6) return
    setIsVerifying(true)
    setError(null)
    try {
      await authApi.verifyPhone(userId, otp)
      setSuccess(true)
      toast.success('Phone verified! Your account is fully active.')
      await refreshUser()
      setTimeout(() => navigate('/dashboard'), 1500)
    } catch (err) {
      setError(extractApiError(err))
    } finally {
      setIsVerifying(false)
    }
  }

  const handleResend = async () => {
    if (cooldown > 0) return
    setIsResending(true)
    try {
      const resp = await authApi.resendOTP(userId, 'phone')
      setCooldown(resp.data.cooldown_seconds || 60)
      toast.success('A new code has been sent via SMS')
      setOtp('')
      setError(null)
    } catch (err) {
      toast.error(extractApiError(err))
    } finally {
      setIsResending(false)
    }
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
          <div className="text-center mb-6 sm:mb-8">
            <div className="w-12 h-12 sm:w-14 sm:h-14 bg-brand-500/10 border border-brand-500/20 rounded-2xl flex items-center justify-center mx-auto mb-3 sm:mb-4">
              {success
                ? <CheckCircle className="w-6 h-6 sm:w-7 sm:h-7 text-brand-400" />
                : <Phone className="w-6 h-6 sm:w-7 sm:h-7 text-brand-400" />
              }
            </div>
            <h1 className="text-lg sm:text-xl font-bold text-white mb-2">
              {success ? 'Phone Verified!' : 'Verify Your Mobile'}
            </h1>
            <p className="text-slate-400 text-xs sm:text-sm">
              {success
                ? 'Account fully verified. Taking you to dashboard…'
                : 'Enter the 6-digit code sent to your mobile number via SMS.'
              }
            </p>
          </div>

          {!success && (
            <>
              {error && (
                <div className="flex items-start gap-2 p-3 bg-red-500/10 border border-red-500/20 rounded-lg mb-6" role="alert">
                  <AlertCircle className="w-4 h-4 text-red-400 mt-0.5 flex-shrink-0" />
                  <p className="text-red-400 text-sm">{error}</p>
                </div>
              )}

              <OTPInput value={otp} onChange={setOtp} disabled={isVerifying} />

              <button
                onClick={handleVerify}
                disabled={otp.length !== 6 || isVerifying}
                className="btn-primary w-full mt-6"
              >
                {isVerifying ? (
                  <span className="flex items-center justify-center gap-2">
                    <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Verifying…
                  </span>
                ) : 'Verify Phone'}
              </button>

              <div className="mt-4 text-center">
                <button
                  onClick={handleResend}
                  disabled={cooldown > 0 || isResending}
                  className="text-sm text-slate-400 hover:text-brand-400 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-1.5 mx-auto"
                >
                  <RefreshCw className={clsx('w-3.5 h-3.5', isResending && 'animate-spin')} />
                  {cooldown > 0 ? `Resend in ${cooldown}s` : "Didn't receive it? Resend SMS"}
                </button>
              </div>
            </>
          )}
        </div>

        <p className="mt-6 text-center text-sm text-slate-600">
          Step 2 of 2: Phone verification
        </p>
      </div>
    </div>
  )
}
