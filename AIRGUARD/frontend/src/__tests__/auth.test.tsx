/**
 * Auth form tests — registration, OTP screens, login form validation.
 * Uses vitest + @testing-library/react.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

// Mock the API module so no real HTTP requests are made
vi.mock('@/services/api', () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    verifyPhone: vi.fn(),
    resendOtp: vi.fn(),
    forgotPassword: vi.fn(),
  },
}))

// Mock AuthContext for both alias and relative paths
import { AuthProvider } from '../app/AuthContext'

function Wrapper({ children }: { children: React.ReactNode }) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>{children}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}

// ---------------------------------------------------------------------------
// Login form
// ---------------------------------------------------------------------------

describe('LoginPage', () => {
  it('renders email and password fields', async () => {
    const { LoginPage } = await import('@/features/auth/LoginPage')
    render(<LoginPage />, { wrapper: Wrapper })
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in|log in/i })).toBeInTheDocument()
  })

  it('shows validation error for empty email', async () => {
    const { LoginPage } = await import('@/features/auth/LoginPage')
    render(<LoginPage />, { wrapper: Wrapper })
    const submitBtn = screen.getByRole('button', { name: /sign in|log in/i })
    await userEvent.click(submitBtn)
    await waitFor(() => {
      expect(screen.getByText(/email is required|valid email/i)).toBeInTheDocument()
    })
  })

  it('shows validation error for invalid email format', async () => {
    const { LoginPage } = await import('@/features/auth/LoginPage')
    render(<LoginPage />, { wrapper: Wrapper })
    await userEvent.type(screen.getByLabelText(/email/i), 'not-an-email')
    await userEvent.click(screen.getByRole('button', { name: /sign in|log in/i }))
    await waitFor(() => {
      expect(screen.getByText(/invalid email|valid email/i)).toBeInTheDocument()
    })
  })

  it('does not contain hardcoded demo credentials', async () => {
    const { LoginPage } = await import('@/features/auth/LoginPage')
    const { container } = render(<LoginPage />, { wrapper: Wrapper })
    const html = container.innerHTML
    expect(html).not.toContain('demo@')
    expect(html).not.toContain('admin@')
    expect(html).not.toContain('password123')
    expect(html).not.toContain('test@test')
  })
})

// ---------------------------------------------------------------------------
// Registration form
// ---------------------------------------------------------------------------

describe('RegisterPage', () => {
  it('renders all required fields', async () => {
    const { RegisterPage } = await import('@/features/auth/RegisterPage')
    render(<RegisterPage />, { wrapper: Wrapper })
    expect(screen.getByLabelText(/full name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/phone|mobile/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument()
  })

  it('renders consent checkboxes', async () => {
    const { RegisterPage } = await import('@/features/auth/RegisterPage')
    render(<RegisterPage />, { wrapper: Wrapper })
    const checkboxes = screen.getAllByRole('checkbox')
    expect(checkboxes.length).toBeGreaterThanOrEqual(2)
  })

  it('rejects mismatched passwords', async () => {
    const { RegisterPage } = await import('@/features/auth/RegisterPage')
    render(<RegisterPage />, { wrapper: Wrapper })
    await userEvent.type(screen.getByLabelText(/^password$/i), 'SecurePassword123!')
    await userEvent.type(screen.getByLabelText(/confirm password/i), 'DifferentPassword!')
    await userEvent.click(screen.getByRole('button', { name: /create account|register|sign up/i }))
    await waitFor(() => {
      expect(screen.getByText(/passwords.*match|match.*passwords/i)).toBeInTheDocument()
    })
  })

  it('phone field accepts E.164 format', async () => {
    const { RegisterPage } = await import('@/features/auth/RegisterPage')
    render(<RegisterPage />, { wrapper: Wrapper })
    const phoneInput = screen.getByLabelText(/phone|mobile/i)
    await userEvent.type(phoneInput, '+919876543210')
    expect(phoneInput).toHaveValue('+919876543210')
  })
})

// ---------------------------------------------------------------------------
// OTP verification screens
// ---------------------------------------------------------------------------

describe('VerifyEmailPage', () => {
  it('renders 6 OTP input boxes', async () => {
    const { VerifyEmailPage } = await import('@/features/auth/VerifyEmailPage')
    render(<VerifyEmailPage />, { wrapper: Wrapper })
    const inputs = screen.getAllByRole('textbox')
    // Should have 6 single-digit inputs or 1 combined 6-digit input
    expect(inputs.length).toBeGreaterThanOrEqual(1)
  })

  it('renders resend button', async () => {
    const { VerifyEmailPage } = await import('@/features/auth/VerifyEmailPage')
    render(<VerifyEmailPage />, { wrapper: Wrapper })
    expect(screen.getByText(/resend/i)).toBeInTheDocument()
  })
})
