import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, Building2, MapPin, Search } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { formatCurrencyRange, formatDate, humanizeLabel } from '../lib/format';
import { Alert, EmptyState, LoadingState } from '../components/ui';

export default function JobBoardPage() {
  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState('');
  const [workplaceType, setWorkplaceType] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadJobs = async (query = search, wp = workplaceType) => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      if (query.trim()) params.set('search', query.trim());
      if (wp) params.set('workplace_type', wp);
      const qs = params.toString();
      const data = await apiRequest(`/api/v1/portal/jobs${qs ? `?${qs}` : ''}`, {
        auth: false,
      });
      setJobs(data || []);
    } catch (err) {
      setError(err.message || 'Failed to load open jobs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs('', '');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = (e) => {
    e.preventDefault();
    loadJobs(search, workplaceType);
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">
          Open Positions
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Discover published roles across hiring teams on ZABHRIX.
        </p>
      </div>

      {/* Filters */}
      <form
        onSubmit={handleSubmit}
        className="mb-8 flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row"
      >
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search job title, skills, or city..."
            className="w-full rounded-xl border border-slate-300 py-2.5 pr-4 pl-10 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
          />
        </div>
        <select
          value={workplaceType}
          onChange={(e) => {
            setWorkplaceType(e.target.value);
            loadJobs(search, e.target.value);
          }}
          className="rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All workplaces</option>
          <option value="ONSITE">Onsite</option>
          <option value="HYBRID">Hybrid</option>
          <option value="REMOTE">Remote</option>
        </select>
        <button
          type="submit"
          className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700"
        >
          Search
        </button>
      </form>

      {error && <Alert type="error" className="mb-6">{error}</Alert>}

      {loading ? (
        <LoadingState label="Loading open roles..." />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No published jobs match your search"
          description="Try clearing your filters or check back soon as new roles are published."
        />
      ) : (
        <div className="grid gap-4">
          {jobs.map((job) => (
            <Link
              key={job.id}
              to={`/jobs/${job.id}`}
              className="group block rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition hover:border-indigo-300 hover:shadow-md"
            >
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-500">
                    <span className="inline-flex items-center gap-1 text-indigo-600">
                      <Building2 className="h-3.5 w-3.5" />
                      {job.organization_name}
                    </span>
                    <span>•</span>
                    <span>{humanizeLabel(job.employment_type)}</span>
                    <span>•</span>
                    <span>{humanizeLabel(job.workplace_type)}</span>
                  </div>
                  <h2 className="mt-1.5 text-lg font-bold text-slate-900 group-hover:text-indigo-600">
                    {job.title}
                  </h2>
                  <p className="mt-1.5 line-clamp-2 text-sm text-slate-600">
                    {job.description}
                  </p>
                  {job.requirements?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {job.requirements.slice(0, 6).map((req) => (
                        <span
                          key={req.id}
                          className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                        >
                          {req.name}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex shrink-0 flex-col items-start gap-1.5 text-xs text-slate-500 sm:items-end">
                  <span className="inline-flex items-center gap-1 font-semibold text-slate-900">
                    {formatCurrencyRange(job.salary_min, job.salary_max, job.currency)}
                  </span>
                  {job.location && (
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" />
                      {job.location}
                    </span>
                  )}
                  <span>Posted {formatDate(job.published_at)}</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
