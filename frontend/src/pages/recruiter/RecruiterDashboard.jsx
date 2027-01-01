import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Plus,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiRequest } from '../../lib/api';
import { canWriteOrgData, formatDate, humanizeLabel } from '../../lib/format';
import { Alert, LoadingState, StatusBadge } from '../../components/ui';

export default function RecruiterDashboard() {
  const { activeOrganization, activeRole } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([
      apiRequest('/api/v1/jobs/'),
      apiRequest('/api/v1/candidates/'),
    ])
      .then(([jobsData, candidatesData]) => {
        setJobs(jobsData || []);
        setCandidates(candidatesData || []);
      })
      .catch((err) => setError(err.message || 'Failed to load dashboard'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState label="Loading workspace..." />;

  const publishedCount = jobs.filter((j) => j.status === 'PUBLISHED').length;
  const draftCount = jobs.filter((j) => j.status === 'DRAFT').length;

  const stats = [
    { label: 'Total Jobs', value: jobs.length, icon: Briefcase, tint: 'bg-indigo-50 text-indigo-600' },
    { label: 'Published Roles', value: publishedCount, icon: CheckCircle2, tint: 'bg-emerald-50 text-emerald-600' },
    { label: 'Draft Jobs', value: draftCount, icon: Sparkles, tint: 'bg-amber-50 text-amber-600' },
    { label: 'Candidates in Org', value: candidates.length, icon: UserCheck, tint: 'bg-sky-50 text-sky-600' },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            {activeOrganization?.organization_name || 'Recruiter Dashboard'}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage open positions, parse resumes, and review explainable candidate matches.
          </p>
        </div>
        {canWriteOrgData(activeRole) && (
          <Link
            to="/recruiter/jobs/new"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Create Job
          </Link>
        )}
      </div>

      {error && <Alert type="error">{error}</Alert>}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, tint }) => (
          <div
            key={label}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {label}
              </span>
              <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${tint}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
            <div className="tabular-nums mt-3 text-3xl font-extrabold text-slate-900">
              {value}
            </div>
          </div>
        ))}
      </div>

      {/* Recent Jobs & Candidates */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Recent Jobs</h2>
            <Link
              to="/recruiter/jobs"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {jobs.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No jobs created yet.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {jobs.slice(0, 5).map((job) => (
                <Link
                  key={job.id}
                  to={`/recruiter/jobs/${job.id}`}
                  className="flex items-center justify-between gap-3 py-3 transition hover:bg-slate-50/70"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-slate-900">
                      {job.title}
                    </div>
                    <div className="text-xs text-slate-500">
                      {job.location || 'Unspecified'} • {humanizeLabel(job.workplace_type)}
                    </div>
                  </div>
                  <StatusBadge status={job.status} />
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Recent Candidates</h2>
            <Link
              to="/recruiter/candidates"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {candidates.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No candidates yet. Upload resumes from any job workspace.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {candidates.slice(0, 5).map((cand) => (
                <Link
                  key={cand.id}
                  to={`/recruiter/candidates/${cand.id}`}
                  className="flex items-center justify-between gap-3 py-3 transition hover:bg-slate-50/70"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-slate-900">
                      {cand.full_name || cand.email || 'Unnamed candidate'}
                    </div>
                    <div className="truncate text-xs text-slate-500">
                      {cand.email || 'No email extracted'}
                    </div>
                  </div>
                  <span className="shrink-0 text-xs text-slate-400">
                    {formatDate(cand.created_at)}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
