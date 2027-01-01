import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, UserCheck } from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { formatDate } from '../../lib/format';
import { Alert, EmptyState, LoadingState } from '../../components/ui';

export default function CandidatesListPage() {
  const [candidates, setCandidates] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest('/api/v1/candidates/')
      .then((data) => setCandidates(data || []))
      .catch((err) => setError(err.message || 'Failed to load candidates'))
      .finally(() => setLoading(false));
  }, []);

  const filtered = candidates.filter((c) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      (c.full_name || '').toLowerCase().includes(q) ||
      (c.email || '').toLowerCase().includes(q) ||
      (c.location || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Candidates
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Organization-scoped talent pool from direct applications and bulk resume uploads.
        </p>
      </div>

      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name, email, or city..."
          className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-4 pl-10 text-sm focus:border-indigo-500 focus:outline-none"
        />
      </div>

      {error && <Alert type="error">{error}</Alert>}

      {loading ? (
        <LoadingState label="Loading candidates..." />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={UserCheck}
          title="No candidates found"
          description="Upload resumes inside any job workspace or publish jobs so candidates can apply."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Candidate</th>
                  <th className="px-5 py-3.5">Email</th>
                  <th className="px-5 py-3.5">Phone</th>
                  <th className="px-5 py-3.5">Location</th>
                  <th className="px-5 py-3.5">Added</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((cand) => (
                  <tr key={cand.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-semibold text-slate-900">
                      <Link
                        to={`/recruiter/candidates/${cand.id}`}
                        className="hover:text-indigo-600"
                      >
                        {cand.full_name || 'Unnamed candidate'}
                      </Link>
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {cand.email || '—'}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {cand.phone || '—'}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {cand.location || '—'}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {formatDate(cand.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
