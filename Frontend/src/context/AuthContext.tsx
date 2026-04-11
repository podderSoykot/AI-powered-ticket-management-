import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import * as authApi from "../api/auth";
import { ApiError, getToken, setToken } from "../api/http";
import type { UserOut } from "../api/types";

type AuthState = {
  user: UserOut | null;
  loading: boolean;
  error: string | null;
};

type AuthContextValue = AuthState & {
  login: (email: string, password: string) => Promise<UserOut | null>;
  staffLogin: (email: string, password: string) => Promise<UserOut | null>;
  register: (email: string, fullName: string, password: string) => Promise<UserOut | null>;
  logout: () => void;
  refreshUser: () => Promise<UserOut | null>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(!!getToken());
  const [error, setError] = useState<string | null>(null);

  const refreshUser = useCallback(async (): Promise<UserOut | null> => {
    if (!getToken()) {
      setUser(null);
      setLoading(false);
      return null;
    }
    setLoading(true);
    setError(null);
    try {
      const me = await authApi.fetchMe();
      setUser(me);
      return me;
    } catch (e) {
      setUser(null);
      setToken(null);
      if (e instanceof ApiError && e.status === 401) setError(null);
      else if (e instanceof Error) setError(e.message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    setError(null);
    const { access_token } = await authApi.login(email, password);
    setToken(access_token);
    return await refreshUser();
  }, [refreshUser]);

  const staffLogin = useCallback(async (email: string, password: string) => {
    setError(null);
    const { access_token } = await authApi.staffLogin(email, password);
    setToken(access_token);
    return await refreshUser();
  }, [refreshUser]);

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      setError(null);
      const { access_token } = await authApi.register(email, fullName, password);
      setToken(access_token);
      return await refreshUser();
    },
    [refreshUser]
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    setError(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      error,
      login,
      staffLogin,
      register,
      logout,
      refreshUser,
    }),
    [user, loading, error, login, staffLogin, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
