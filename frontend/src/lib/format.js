export function formatCurrencyRange(min, max, currency = 'INR') {
  if (min == null && max == null) return 'Compensation not disclosed';
  const fmt = (value) => {
    const num = Number(value);
    if (Number.isNaN(num)) return String(value);
    try {
      return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency,
        maximumFractionDigits: 0,
      }).format(num);
    } catch {
      return `${currency} ${num.toLocaleString()}`;
    }
  };
  if (min != null && max != null) return `${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `From ${fmt(min)}`;
  return `Up to ${fmt(max)}`;
}

export function formatDate(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function humanizeLabel(value) {
  if (!value) return '—';
  return String(value)
    .toLowerCase()
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

export function isRecruiterRole(role) {
  return ['ADMIN', 'RECRUITER', 'HIRING_MANAGER'].includes(String(role || '').toUpperCase());
}

export function canWriteOrgData(role) {
  return ['ADMIN', 'RECRUITER'].includes(String(role || '').toUpperCase());
}

export const APPLICATION_STATUS_TRANSITIONS = {
  NEW: ['UNDER_REVIEW', 'SHORTLISTED', 'REJECTED', 'WITHDRAWN'],
  UNDER_REVIEW: ['SHORTLISTED', 'INTERVIEW', 'REJECTED', 'WITHDRAWN'],
  SHORTLISTED: ['INTERVIEW', 'REJECTED', 'HIRED', 'WITHDRAWN'],
  INTERVIEW: ['SHORTLISTED', 'REJECTED', 'HIRED', 'WITHDRAWN'],
  REJECTED: ['UNDER_REVIEW'],
  HIRED: [],
  WITHDRAWN: [],
};
