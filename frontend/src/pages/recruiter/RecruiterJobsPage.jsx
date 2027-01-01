import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, MapPin, Plus } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiRequest } from '../../lib/api';
import {
  canWriteOrgData,
  formatCurrencyRange,
  formatDate,
  humanizeLabel,
} from '../../lib/format';
import { Alert, EmptyState, LoadingState, StatusBadge } from '../../components/ui';

export default function RecruiterJobsPage() {
  const { activeRole } = useAuth();
  const canWrite = canWriteOrgData(activeRole);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionBusyId, setActionBusyId] = useState(null);

  const loadJobs = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest('/api/v1/jobs/');
      setJobs(data || []);
    } catch (err) {
      setError(err.message || 'Failed to load jobs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, []);

  const handleTransition = async (jobId, action) => {
    setActionBusyId(jobId);
    setError('');
    try {
      await apiRequest(`/api/v1/jobs/${jobId}/${action}`, { method: 'PATCH' });
      await loadJobs();
    } catch (err) {
      setError(err.message || `Could not ${action} job`);
    } finally {
      setActionBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Jobs</h1>
          <p className="mt-1 text-sm text-slate-600">
            Create job openings, publish them to the candidate portal, and manage intake.
          </p>
        </div>
        {canWrite && (
          <Link
            to="/recruiter/jobs/new"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" /> Create Job
          </Link>
        )}
      </div>

      {error && <Alert type="error">{error}</Alert>}

      {loading ? (
        <LoadingState label="Loading jobs..." />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No jobs yet"
          description="Create your first job opening with structured requirements to enable bulk resume parsing and AI matching."
          action={
            canWrite && (
              <Link
                to="/recruiter/jobs/new"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                <Plus className="h-4 w-4" /> Create Job
              </Link>
            )
          }
        />
      ) : (
        <div className="grid gap-4">
          {jobs.map((job) => (
            <div
              key={job.id}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition hover:border-slate-300"
            >
              <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Link
                      to={`/recruiter/jobs/${job.id}`}
                      className="text-lg font-bold text-slate-900 hover:text-indigo-600"
                    >
                      {job.title}
                    </Link>
                    <StatusBadge status={job.status} />
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                    {job.department && <span>{job.department}</span>}
                    {job.location && (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" />
                        {job.location}
                      </span>
                    )}
                    <span>{humanizeLabel(job.employment_type)}</span>
                    <span>{humanizeLabel(job.workplace_type)}</span>
                    <span>{job.requirements?.length || 0} requirements</span>
                    <span>Created {formatDate(job.created_at)}</span>
                  </div>
                  <div className="mt-2 text-xs font-medium text-slate-700">
                    {formatCurrencyRange(job.salary_min, job.salary_max, job.currency)}
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Link
                    to={`/recruiter/jobs/${job.id}`}
                    className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
                  >
                    Open Workspace
                  </Link>
                  {canWrite && job.status === 'DRAFT' && (
                    <button
                      disabled={actionBusyId === job.id}
                      onClick={() => handleTransition(job.id, 'publish')}
                      className="rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Publish
                    </button>
                  )}
                  {canWrite && job.status === 'PUBLISHED' && (
                    <button
                      disabled={actionBusyId === job.id}
                      onClick={() => handleTransition(job.id, 'pause')}
                      className="rounded-xl bg-amber-500 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-amber-600 disabled:opacity-50"
                    >
                      Pause
                    </button>
                  )}
                  {canWrite && job.status !== 'CLOSED' && (
                    <button
                      disabled={actionBusyId === job.id}
                      onClick={() => handleTransition(job.id, 'close')}
                      className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 disabled:opacity-50"
                    >
                      Close
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
