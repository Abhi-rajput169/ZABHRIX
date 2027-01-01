import { AlertCircle, CheckCircle2, Info, Loader2 } from 'lucide-react';
import { humanizeLabel } from '../lib/format';

const BADGE_STYLES = {
  PUBLISHED: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  HIRED: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  PROCESSED: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  COMPLETED: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  SHORTLISTED: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  INTERVIEW: 'bg-violet-50 text-violet-700 ring-violet-200',
  UNDER_REVIEW: 'bg-sky-50 text-sky-700 ring-sky-200',
  NEW: 'bg-amber-50 text-amber-700 ring-amber-200',
  PENDING: 'bg-amber-50 text-amber-700 ring-amber-200',
  PAUSED: 'bg-amber-50 text-amber-700 ring-amber-200',
  DUPLICATE_RESUME: 'bg-amber-50 text-amber-700 ring-amber-200',
  DRAFT: 'bg-slate-100 text-slate-700 ring-slate-200',
  PROCESSING: 'bg-sky-50 text-sky-700 ring-sky-200',
  REJECTED: 'bg-rose-50 text-rose-700 ring-rose-200',
  FAILED: 'bg-rose-50 text-rose-700 ring-rose-200',
  PARSING_FAILED: 'bg-rose-50 text-rose-700 ring-rose-200',
  WITHDRAWN: 'bg-slate-100 text-slate-600 ring-slate-200',
  CLOSED: 'bg-rose-50 text-rose-700 ring-rose-200',
  ADMIN: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  RECRUITER: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  HIRING_MANAGER: 'bg-sky-50 text-sky-700 ring-sky-200',
  CANDIDATE: 'bg-slate-100 text-slate-700 ring-slate-200',
  INVITED: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  IN_PROGRESS: 'bg-sky-50 text-sky-700 ring-sky-200',
  STRONG_ADVANCE: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  ADVANCE: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  HOLD: 'bg-amber-50 text-amber-700 ring-amber-200',
  DO_NOT_ADVANCE: 'bg-rose-50 text-rose-700 ring-rose-200',
};

export function StatusBadge({ status, className = '' }) {
  const style =
    BADGE_STYLES[String(status || '').toUpperCase()] ||
    'bg-slate-100 text-slate-700 ring-slate-200';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${style} ${className}`}
    >
      {humanizeLabel(status)}
    </span>
  );
}

export function Alert({ type = 'error', children, className = '' }) {
  const styles = {
    error: 'bg-rose-50 border-rose-200 text-rose-800',
    success: 'bg-emerald-50 border-emerald-200 text-emerald-800',
    info: 'bg-indigo-50 border-indigo-200 text-indigo-800',
    warning: 'bg-amber-50 border-amber-200 text-amber-800',
  };
  const Icon =
    type === 'success'
      ? CheckCircle2
      : type === 'info'
        ? Info
        : AlertCircle;

  return (
    <div
      className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm ${styles[type] || styles.info} ${className}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="leading-relaxed">{children}</div>
    </div>
  );
}

export function LoadingState({ label = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-slate-500">
      <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
      {Icon && (
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      {description && (
        <p className="mt-1.5 max-w-md text-sm text-slate-500">{description}</p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function BrandLogo({ dark = false }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 font-extrabold text-white shadow-sm shadow-indigo-600/30">
        Z
      </div>
      <div className="leading-tight">
        <div
          className={`text-sm font-bold tracking-wide ${dark ? 'text-white' : 'text-slate-900'}`}
        >
          ZABHRIX
        </div>
        <div
          className={`text-[10px] font-medium uppercase tracking-widest ${dark ? 'text-slate-400' : 'text-slate-500'}`}
        >
          Talent AI
        </div>
      </div>
    </div>
  );
}
