/** Small design-system primitives so every page looks consistent. */
import { AlertTriangle, Loader2 } from 'lucide-react'
import { Link } from 'react-router-dom'

const BUTTON_VARIANTS = {
  primary:
    'bg-indigo-600 text-white shadow-sm shadow-indigo-600/25 hover:bg-indigo-500 active:bg-indigo-700',
  secondary: 'bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 hover:ring-slate-300',
  danger: 'bg-rose-600 text-white shadow-sm shadow-rose-600/25 hover:bg-rose-500',
  success: 'bg-emerald-600 text-white shadow-sm shadow-emerald-600/25 hover:bg-emerald-500',
  ghost: 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
}

const BUTTON_SIZES = {
  sm: 'h-8 px-3 text-xs',
  md: 'h-10 px-4 text-sm',
  lg: 'h-12 px-6 text-base',
}

function buttonClassName(variant, size, extraClassName) {
  return `inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON_VARIANTS[variant]} ${BUTTON_SIZES[size]} ${extraClassName}`
}

/** A router link styled as a button; nesting <button> inside <a> is invalid HTML. */
export function ButtonLink({ variant = 'primary', size = 'md', className = '', children, ...linkProps }) {
  return (
    <Link className={buttonClassName(variant, size, className)} {...linkProps}>
      {children}
    </Link>
  )
}

export function Button({
  variant = 'primary',
  size = 'md',
  isLoading = false,
  className = '',
  children,
  disabled,
  ...buttonProps
}) {
  return (
    <button
      className={buttonClassName(variant, size, className)}
      disabled={disabled || isLoading}
      {...buttonProps}
    >
      {isLoading && <Loader2 className="size-4 animate-spin" />}
      {children}
    </button>
  )
}

export function Card({ className = '', children }) {
  return (
    <div className={`rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/70 ${className}`}>{children}</div>
  )
}

export function Input({ className = '', ...inputProps }) {
  return (
    <input
      className={`h-10 w-full rounded-xl border-0 bg-white px-3 text-sm text-slate-900 ring-1 ring-slate-200 transition outline-none placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 ${className}`}
      {...inputProps}
    />
  )
}

export function Textarea({ className = '', ...textareaProps }) {
  return (
    <textarea
      className={`w-full rounded-xl border-0 bg-white px-3 py-2 text-sm text-slate-900 ring-1 ring-slate-200 transition outline-none placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 ${className}`}
      {...textareaProps}
    />
  )
}

export function Field({ label, hint, children, className = '' }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1.5 block text-sm font-medium text-slate-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  )
}

export function PageLoader({ label = 'Loading…' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500">
      <Loader2 className="size-8 animate-spin text-indigo-500" />
      <span className="text-sm">{label}</span>
    </div>
  )
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-200 bg-white/50 px-6 py-16 text-center">
      {Icon && (
        <div className="mb-4 rounded-2xl bg-indigo-50 p-4 text-indigo-500">
          <Icon className="size-7" />
        </div>
      )}
      <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl bg-rose-50 px-6 py-12 text-center ring-1 ring-rose-100">
      <AlertTriangle className="size-8 text-rose-500" />
      <p className="text-sm font-medium text-rose-700">{error?.message ?? 'Something went wrong'}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}

const STAT_TONES = {
  indigo: 'bg-indigo-50 text-indigo-600',
  emerald: 'bg-emerald-50 text-emerald-600',
  amber: 'bg-amber-50 text-amber-600',
  rose: 'bg-rose-50 text-rose-600',
  sky: 'bg-sky-50 text-sky-600',
  slate: 'bg-slate-100 text-slate-600',
}

export function StatCard({ label, value, hint, icon: Icon, tone = 'indigo' }) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-slate-500">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
        </div>
        {Icon && (
          <div className={`rounded-xl p-2.5 ${STAT_TONES[tone]}`}>
            <Icon className="size-5" />
          </div>
        )}
      </div>
    </Card>
  )
}

export function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>
        {description && <p className="mt-1 text-slate-500">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}
