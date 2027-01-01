import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Building2,
  CheckCircle2,
  MapPin,
  UploadCloud,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { formatCurrencyRange, formatDate, humanizeLabel } from '../lib/format';
import { Alert, LoadingState } from '../components/ui';

export default function JobDetailPage() {
  const { jobId } = useParams();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [resumeFile, setResumeFile] = useState(null);
  const [applyError, setApplyError] = useState('');
  const [applySuccess, setApplySuccess] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/v1/portal/jobs/${jobId}`, { auth: false })
      .then((data) => setJob(data))
      .catch((err) => setError(err.message || 'Job not found'))
      .finally(() => setLoading(false));
  }, [jobId]);

  const handleApply = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      navigate('/login', { state: { from: `/jobs/${jobId}` } });
      return;
    }

    setApplyError('');
    setSubmitting(true);
    try {
      const formData = new FormData();
      if (phone.trim()) formData.append('phone', phone.trim());
      if (location.trim()) formData.append('location', location.trim());
      if (linkedinUrl.trim()) formData.append('linkedin_url', linkedinUrl.trim());
      if (resumeFile) formData.append('resume', resumeFile);

      await apiRequest(`/api/v1/portal/jobs/${jobId}/apply`, {
        method: 'POST',
        body: formData,
      });
      setApplySuccess(true);
    } catch (err) {
      setApplyError(err.message || 'Application failed');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState label="Loading job details..." />;
  if (error || !job) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <Alert type="error">{error || 'Published job not found'}</Alert>
        <Link
          to="/jobs"
          className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-600"
        >
          <ArrowLeft className="h-4 w-4" /> Back to open jobs
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        to="/jobs"
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" /> All open jobs
      </Link>

      <div className="grid gap-8 lg:grid-cols-3">
        {/* Job details */}
        <div className="space-y-6 lg:col-span-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-xs">
            <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1 text-indigo-600">
                <Building2 className="h-3.5 w-3.5" />
                {job.organization_name}
              </span>
              {job.department && (
                <>
                  <span>•</span>
                  <span>{job.department}</span>
                </>
              )}
              <span>•</span>
              <span>{humanizeLabel(job.employment_type)}</span>
              <span>•</span>
              <span>{humanizeLabel(job.workplace_type)}</span>
            </div>

            <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
              {job.title}
            </h1>

            <div className="mt-4 flex flex-wrap gap-4 text-sm text-slate-600">
              <span className="font-semibold text-slate-900">
                {formatCurrencyRange(job.salary_min, job.salary_max, job.currency)}
              </span>
              {job.location && (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-4 w-4 text-slate-400" />
                  {job.location}
                </span>
              )}
              {job.closing_at && <span>Closes {formatDate(job.closing_at)}</span>}
            </div>

            <div className="mt-8 border-t border-slate-100 pt-6">
              <h2 className="text-base font-semibold text-slate-900">
                About this role
              </h2>
              <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                {job.description}
              </p>
            </div>

            {job.requirements?.length > 0 && (
              <div className="mt-8 border-t border-slate-100 pt-6">
                <h2 className="text-base font-semibold text-slate-900">
                  Requirements
                </h2>
                <ul className="mt-4 space-y-2.5">
                  {job.requirements.map((req) => (
                    <li
                      key={req.id}
                      className="flex items-start justify-between gap-3 rounded-xl bg-slate-50 px-4 py-3 text-sm"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">
                          {req.name}
                        </span>
                        <span className="ml-2 text-xs text-slate-500">
                          {humanizeLabel(req.requirement_type)}
                          {req.min_years != null ? ` • ${req.min_years}+ yrs` : ''}
                        </span>
                        {req.description && (
                          <p className="mt-0.5 text-xs text-slate-600">
                            {req.description}
                          </p>
                        )}
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          req.is_mandatory
                            ? 'bg-indigo-50 text-indigo-700'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {req.is_mandatory ? 'Required' : 'Preferred'}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>

        {/* Apply sidebar */}
        <div>
          <div className="sticky top-24 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-lg font-bold text-slate-900">Apply for this role</h2>
            {applySuccess ? (
              <div className="mt-4 space-y-4">
                <Alert type="success">
                  <div className="font-semibold">Application submitted!</div>
                  <p className="mt-0.5 text-xs">
                    Your resume has been parsed and sent to the hiring team.
                  </p>
                </Alert>
                <Link
                  to="/portal"
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  <CheckCircle2 className="h-4 w-4" /> Track My Applications
                </Link>
              </div>
            ) : !isAuthenticated ? (
              <div className="mt-4 space-y-4">
                <p className="text-sm text-slate-600">
                  Sign in or create a free candidate account to submit your application
                  and track its status.
                </p>
                <Link
                  to="/login"
                  state={{ from: `/jobs/${jobId}` }}
                  className="block w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-center text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  Sign in to Apply
                </Link>
                <Link
                  to="/register?mode=candidate"
                  className="block w-full rounded-xl border border-slate-300 px-4 py-2.5 text-center text-sm font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Create Candidate Account
                </Link>
              </div>
            ) : (
              <form onSubmit={handleApply} className="mt-4 space-y-4">
                {applyError && <Alert type="error">{applyError}</Alert>}
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Phone
                  </label>
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+91 9876543210"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Location
                  </label>
                  <input
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Bengaluru, India"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    LinkedIn URL
                  </label>
                  <input
                    type="url"
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    placeholder="https://linkedin.com/in/..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Resume (PDF or DOCX, max 10 MB)
                  </label>
                  <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-5 text-center transition hover:border-indigo-400 hover:bg-indigo-50/40">
                    <UploadCloud className="mb-1.5 h-6 w-6 text-indigo-500" />
                    <span className="text-xs font-medium text-slate-700">
                      {resumeFile ? resumeFile.name : 'Click to choose resume'}
                    </span>
                    <input
                      type="file"
                      accept=".pdf,.docx"
                      className="hidden"
                      onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                    />
                  </label>
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
                >
                  {submitting ? 'Submitting...' : 'Submit Application'}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
