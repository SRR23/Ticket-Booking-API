import { Building2, Ticket, UserRound } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'

import { Button, Card, Field, Input } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { canRoleAccessPath } from '../lib/routeAccess'

// Accounts created by `python -m scripts.seed` (see backend README).
const DEMO_ACCOUNTS = [
  { label: 'Customer', email: 'customer@ticketing.dev' },
  { label: 'Organizer', email: 'organizer@ticketing.dev' },
  { label: 'Admin', email: 'admin@ticketing.dev' },
]
const DEMO_PASSWORD = 'password123'

/**
 * Only follow in-app paths from `?next=`. "//evil.com" or "https://..." would be an open redirect.
 */
function safeNextPath(rawNextPath) {
  if (!rawNextPath || !rawNextPath.startsWith('/') || rawNextPath.startsWith('//') || rawNextPath.startsWith('/\\')) {
    return null
  }
  return rawNextPath
}

/** Keep `?next=` when switching between the login and register pages. */
function withNextPath(authPagePath, nextPath) {
  return nextPath ? `${authPagePath}?next=${encodeURIComponent(nextPath)}` : authPagePath
}

/**
 * Where to go after login/sign-up. A requested `?next=` path always wins (e.g. back to the event a guest was booking).
 * Otherwise: organizers/admins -> dashboard; customers -> My Bookings after login,
 * but the events list after sign-up (a brand-new account has no bookings yet).
 */
function landingPathFor(user, requestedPath, { isNewAccount = false } = {}) {
  // Ignore a `next` page this role can't open (e.g. an organizer logging in after a customer left /bookings).
  if (requestedPath && canRoleAccessPath(user.role, requestedPath)) return requestedPath
  if (user.role !== 'CUSTOMER') return '/organizer'
  return isNewAccount ? '/' : '/bookings'
}

function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center py-6">
      <span className="mb-5 flex size-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-fuchsia-500 text-white shadow-lg shadow-indigo-500/30">
        <Ticket className="size-6" />
      </span>
      <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
      <p className="mt-1 mb-8 text-slate-500">{subtitle}</p>
      <Card className="w-full p-6 sm:p-8">{children}</Card>
      <p className="mt-6 text-sm text-slate-500">{footer}</p>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const nextPath = safeNextPath(searchParams.get('next'))
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(formEvent) {
    formEvent.preventDefault()
    setIsSubmitting(true)
    try {
      const user = await login(email, password)
      toast.success(`Welcome back, ${user.full_name.split(' ')[0]}!`)
      navigate(landingPathFor(user, nextPath), { replace: true })
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Log in to book tickets or manage your events."
      footer={
        <>
          New here?{' '}
          <Link to={withNextPath('/register', nextPath)} className="font-semibold text-indigo-600 hover:text-indigo-500">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Email">
          <Input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password">
          <Input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" isLoading={isSubmitting}>
          Log in
        </Button>
      </form>

      <div className="mt-6 border-t border-slate-100 pt-5">
        <p className="mb-2 text-xs font-medium text-slate-500">Demo accounts (password: {DEMO_PASSWORD})</p>
        <div className="flex flex-wrap gap-2">
          {DEMO_ACCOUNTS.map((account) => (
            <button
              key={account.email}
              type="button"
              onClick={() => {
                setEmail(account.email)
                setPassword(DEMO_PASSWORD)
              }}
              className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-indigo-50 hover:text-indigo-700"
            >
              {account.label}
            </button>
          ))}
        </div>
      </div>
    </AuthShell>
  )
}

const ROLE_OPTIONS = [
  { value: 'CUSTOMER', label: 'I want to buy tickets', icon: UserRound },
  { value: 'ORGANIZER', label: 'I organize events', icon: Building2 },
]

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const nextPath = safeNextPath(searchParams.get('next'))
  const [form, setForm] = useState({ full_name: '', email: '', password: '', role: 'CUSTOMER' })
  const [isSubmitting, setIsSubmitting] = useState(false)

  const updateField = (fieldName) => (changeEvent) =>
    setForm((previous) => ({ ...previous, [fieldName]: changeEvent.target.value }))

  async function handleSubmit(formEvent) {
    formEvent.preventDefault()
    setIsSubmitting(true)
    try {
      const user = await register(form)
      toast.success('Account created!')
      navigate(landingPathFor(user, nextPath, { isNewAccount: true }), { replace: true })
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="It takes less than a minute."
      footer={
        <>
          Already have an account?{' '}
          <Link to={withNextPath('/login', nextPath)} className="font-semibold text-indigo-600 hover:text-indigo-500">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-2">
          {ROLE_OPTIONS.map(({ value, label, icon: Icon }) => (
            <button
              key={value}
              type="button"
              onClick={() => setForm((previous) => ({ ...previous, role: value }))}
              className={`flex flex-col items-center gap-2 rounded-xl p-4 text-center text-sm font-medium ring-1 transition ${
                form.role === value
                  ? 'bg-indigo-50 text-indigo-700 ring-2 ring-indigo-500'
                  : 'text-slate-600 ring-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon className="size-5" />
              {label}
            </button>
          ))}
        </div>
        <Field label="Full name">
          <Input required minLength={2} value={form.full_name} onChange={updateField('full_name')} />
        </Field>
        <Field label="Email">
          <Input type="email" required autoComplete="email" value={form.email} onChange={updateField('email')} />
        </Field>
        <Field label="Password" hint="8–64 characters">
          <Input
            type="password"
            required
            minLength={8}
            maxLength={64}
            autoComplete="new-password"
            value={form.password}
            onChange={updateField('password')}
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" isLoading={isSubmitting}>
          Create account
        </Button>
      </form>
    </AuthShell>
  )
}
