import { Link, Outlet, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { isRecruiterRole } from '../lib/format';
import { BrandLogo } from './ui';

export default function PublicLayout() {
  const { isAuthenticated, user, activeRole, logout } = useAuth();
  const navigate = useNavigate();

  const dashboardPath = isRecruiterRole(activeRole) ? '/recruiter' : '/portal';

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-8">
            <Link to="/">
              <BrandLogo />
            </Link>
            <nav className="hidden items-center gap-6 sm:flex">
              <Link
                to="/jobs"
                className="text-sm font-medium text-slate-600 transition hover:text-slate-900"
              >
                Explore Jobs
              </Link>
              {isAuthenticated && !isRecruiterRole(activeRole) && (
                <Link
                  to="/portal"
                  className="text-sm font-medium text-slate-600 transition hover:text-slate-900"
                >
                  My Applications
                </Link>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <>
                <span className="hidden text-xs font-medium text-slate-500 sm:inline">
                  {user?.full_name}
                </span>
                <Link
                  to={dashboardPath}
                  className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700"
                >
                  {isRecruiterRole(activeRole) ? 'Recruiter Workspace' : 'My Portal'}
                </Link>
                <button
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Sign out</span>
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl px-3.5 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 transition hover:bg-indigo-700"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white py-6 text-center text-xs text-slate-500">
        ZABHRIX — AI-Assisted Recruitment Automation. Human recruiters retain final hiring authority.
      </footer>
    </div>
  );
}
