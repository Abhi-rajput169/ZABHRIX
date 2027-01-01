import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getStoredToken, setStoredToken } from '../lib/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [activeOrgId, setActiveOrgId] = useState(null);
  const [activeRole, setActiveRole] = useState(null);
  const [memberships, setMemberships] = useState([]);
  const [loading, setLoading] = useState(true);

  const clearSession = useCallback(() => {
    setStoredToken(null);
    setUser(null);
    setActiveOrgId(null);
    setActiveRole(null);
    setMemberships([]);
  }, []);

  const refreshProfile = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      clearSession();
      setLoading(false);
      return null;
    }

    try {
      const me = await apiRequest('/api/v1/auth/me');
      setUser(me.user);
      setActiveOrgId(me.active_organization_id);
      setActiveRole(me.active_role);
      setMemberships(me.memberships || []);
      return me;
    } catch {
      clearSession();
      return null;
    } finally {
      setLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const applyTokenResponse = useCallback(
    async (tokenResp) => {
      setStoredToken(tokenResp.access_token);
      setUser(tokenResp.user);
      setActiveOrgId(tokenResp.organization?.id || null);
      setActiveRole(tokenResp.role);
      await refreshProfile();
      return tokenResp;
    },
    [refreshProfile],
  );

  const login = useCallback(
    async (payload) => {
      const resp = await apiRequest('/api/v1/auth/login', {
        method: 'POST',
        body: payload,
        auth: false,
      });
      return applyTokenResponse(resp);
    },
    [applyTokenResponse],
  );

  const registerOrganization = useCallback(
    async (payload) => {
      const resp = await apiRequest('/api/v1/auth/register-organization', {
        method: 'POST',
        body: payload,
        auth: false,
      });
      return applyTokenResponse(resp);
    },
    [applyTokenResponse],
  );

  const registerCandidate = useCallback(
    async (payload) => {
      const resp = await apiRequest('/api/v1/auth/register-candidate', {
        method: 'POST',
        body: payload,
        auth: false,
      });
      return applyTokenResponse(resp);
    },
    [applyTokenResponse],
  );

  const switchOrganization = useCallback(
    async (organizationId) => {
      const resp = await apiRequest('/api/v1/auth/switch-organization', {
        method: 'POST',
        body: { organization_id: organizationId },
      });
      return applyTokenResponse(resp);
    },
    [applyTokenResponse],
  );

  const activeOrganization = memberships.find(
    (m) => m.organization_id === activeOrgId,
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        activeOrgId,
        activeOrganization,
        activeRole,
        memberships,
        loading,
        isAuthenticated: Boolean(user),
        login,
        registerOrganization,
        registerCandidate,
        switchOrganization,
        logout: clearSession,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
