import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  Building2,
  Compass,
  LayoutDashboard,
  LogOut,
  Users,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { BrandLogo, StatusBadge } from './ui';

const NAV_ITEMS = [
  { to: '/recruiter', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/recruiter/jobs', label: 'Jobs', icon: Briefcase },
  { to: '/recruiter/candidates', label: 'Candidates', icon: UserCheck },
  { to: '/recruiter/team', label: 'Team', icon: Users },
];

export default function RecruiterLayout() {
  const {
    user,
    activeOrgId,
    activeOrganization,
    activeRole,
    memberships,
    switchOrganization,
    logout,
  } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleOrgSwitch = async (e) => {
    const nextOrgId = e.target.value;
    if (!nextOrgId || nextOrgId === activeOrgId) return;
    await switchOrganization(nextOrgId);
    navigate('/recruiter');
    window.location.reload();
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Dark midnight sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-950 text-slate-300 md:flex">
        <div className="flex h-16 items-center border-b border-slate-800/80 px-5">
          <Link to="/recruiter">
            <BrandLogo dark />
          </Link>
        </div>

        {/* Active organization switcher */}
        <div className="border-b border-slate-800/80 px-4 py-4">
          <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <Building2 className="h-3.5 w-3.5" />
            Workspace
          </div>
          {memberships.length > 1 ? (
            <select
              value={activeOrgId || ''}
              onChange={handleOrgSwitch}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs font-medium text-white focus:border-indigo-500 focus:outline-none"
            >
              {memberships.map((m) => (
                <option key={m.organization_id} value={m.organization_id}>
                  {m.organization_name} ({m.role})
                </option>
              ))}
            </select>
          ) : (
            <div className="truncate rounded-lg bg-slate-900/90 px-3 py-2 text-xs font-semibold text-white">
              {activeOrganization?.organization_name || 'Organization'}
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 px-3 py-4">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/30'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}

          <div className="pt-4">
            <Link
              to="/jobs"
              className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >
              <Compass className="h-4 w-4" />
              Public Job Board
            </Link>
          </div>
        </nav>

        {/* User footer */}
        <div className="border-t border-slate-800/80 p-4">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-white">
                {user?.full_name}
              </div>
              <div className="truncate text-xs text-slate-400">{user?.email}</div>
            </div>
            <StatusBadge status={activeRole} className="shrink-0" />
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-700 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile topbar */}
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 md:hidden">
          <Link to="/recruiter">
            <BrandLogo />
          </Link>
          <div className="flex items-center gap-2">
            <Link
              to="/recruiter/jobs"
              className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Jobs
            </Link>
            <Link
              to="/recruiter/candidates"
              className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Candidates
            </Link>
            <button
              onClick={handleLogout}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              aria-label="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
