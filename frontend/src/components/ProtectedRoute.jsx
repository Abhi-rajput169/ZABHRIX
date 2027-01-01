import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { isRecruiterRole } from '../lib/format';
import { LoadingState } from './ui';

export function ProtectedRecruiterRoute({ children }) {
  const { isAuthenticated, activeRole, loading } = useAuth();
  const location = useLocation();

  if (loading) return <LoadingState label="Checking session..." />;
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  if (!isRecruiterRole(activeRole)) {
    return <Navigate to="/portal" replace />;
  }
  return children;
}

export function ProtectedCandidateRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) return <LoadingState label="Checking session..." />;
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}
