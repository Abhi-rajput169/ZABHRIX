import { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { apiRequest } from '../../lib/api';
import { formatDate } from '../../lib/format';
import { Alert, LoadingState, StatusBadge } from '../../components/ui';

export default function TeamPage() {
  const { activeRole } = useAuth();
  const isAdmin = String(activeRole || '').toUpperCase() === 'ADMIN';
  const canViewMembers = ['ADMIN', 'RECRUITER'].includes(
    String(activeRole || '').toUpperCase(),
  );

  const [members, setMembers] = useState([]);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('RECRUITER');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadMembers = useCallback(async () => {
    if (!canViewMembers) {
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest('/api/v1/auth/members');
      setMembers(data || []);
    } catch (err) {
      setError(err.message || 'Could not load members');
    } finally {
      setLoading(false);
    }
  }, [canViewMembers]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleAddMember = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    setNotice('');
    try {
      await apiRequest('/api/v1/auth/members', {
        method: 'POST',
        body: { full_name: fullName, email, password, role },
      });
      setFullName('');
      setEmail('');
      setPassword('');
      setRole('RECRUITER');
      setNotice('Team member added to your organization.');
      await loadMembers();
    } catch (err) {
      setError(err.message || 'Could not add team member');
    } finally {
      setSubmitting(false);
    }
  };

  if (!canViewMembers) {
    return (
      <Alert type="info">
        Only ADMIN and RECRUITER roles can view organization team members.
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Team</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage recruiters and hiring managers inside your workspace.
        </p>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {notice && <Alert type="success">{notice}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs lg:col-span-2">
          {loading ? (
            <LoadingState label="Loading team..." />
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Member</th>
                  <th className="px-5 py-3.5">Email</th>
                  <th className="px-5 py-3.5">Role</th>
                  <th className="px-5 py-3.5">Joined</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {members.map((m) => (
                  <tr key={m.id}>
                    <td className="px-5 py-3.5 font-semibold text-slate-900">
                      {m.user_full_name || '—'}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {m.user_email || '—'}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={m.role} />
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {formatDate(m.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center gap-2">
            <UserPlus className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-bold text-slate-900">Add Member</h2>
          </div>
          {!isAdmin ? (
            <p className="text-sm text-slate-500">
              Only workspace admins can add new members.
            </p>
          ) : (
            <form onSubmit={handleAddMember} className="space-y-3.5">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Full Name
                </label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Email
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Initial Password
                </label>
                <input
                  type="password"
                  minLength={8}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Role
                </label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="RECRUITER">Recruiter</option>
                  <option value="HIRING_MANAGER">Hiring Manager</option>
                  <option value="ADMIN">Admin</option>
                </select>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting ? 'Adding...' : 'Add to Workspace'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
