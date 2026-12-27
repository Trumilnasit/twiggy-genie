import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, setUnauthorizedHandler, tokenStore, type AuthResponse, type SignupInput, type User } from "../api/client";
import { Spinner, useToast } from "../ui";

export interface QuickProfile {
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
}

interface AuthState {
  token: string | null;
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (input: SignupInput) => Promise<void>;
  quickStart: (profile: QuickProfile) => Promise<void>;
  logout: () => void;
  /** Voluntary sign-out: the next sign-in starts at /chat instead of returning to the old page. */
  signOut: () => void;
  signedOut: boolean;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const [token, setToken] = useState<string | null>(tokenStore.get());
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(token !== null);
  const [signedOut, setSignedOut] = useState(false);
  const loadedFor = useRef<string | null>(null);

  const logout = useCallback(() => {
    tokenStore.clear();
    loadedFor.current = null;
    setToken(null);
    setUser(null);
  }, []);

  const signOut = useCallback(() => {
    setSignedOut(true);
    logout();
  }, [logout]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      logout();
      toast("Session expired, please sign in again.", "info");
    });
    return () => setUnauthorizedHandler(null);
  }, [logout, toast]);

  const refreshProfile = useCallback(async () => {
    setUser(await api.get<User>("/api/me"));
  }, []);

  useEffect(() => {
    if (!token || loadedFor.current === token) return;
    loadedFor.current = token;
    setLoading(true);
    refreshProfile()
      .catch(logout)
      .finally(() => setLoading(false));
  }, [token, refreshProfile, logout]);

  const accept = (auth: AuthResponse) => {
    tokenStore.set(auth.token);
    loadedFor.current = auth.token;
    setUser(auth.user);
    setLoading(false);
    setSignedOut(false);
    setToken(auth.token);
  };

  const login = async (email: string, password: string) =>
    accept(await api.post<AuthResponse>("/api/auth/login", { email, password }));
  const signup = async (input: SignupInput) => accept(await api.post<AuthResponse>("/api/auth/signup", input));
  const quickStart = async (profile: QuickProfile) => {
    const { token: newToken } = await api.post<{ token: string }>("/api/eval/token", profile);
    tokenStore.set(newToken);
    setSignedOut(false);
    setToken(newToken);
  };

  return (
    <AuthContext.Provider value={{ token, user, loading, login, signup, quickStart, logout, signOut, signedOut, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export const needsOnboarding = (user: User) => user.onboarded === false;

function FullPageSpinner() {
  return <div className="grid min-h-screen place-items-center"><Spinner label="Loading your profile" /></div>;
}

/**
 * Signed-in only. New users are sent to /welcome until onboarding is finished;
 * pass `onboarding` on the /welcome route itself to invert that rule.
 */
export function ProtectedRoute({ children, onboarding = false }: { children: ReactNode; onboarding?: boolean }) {
  const { token, user, loading, signedOut } = useAuth();
  const location = useLocation();
  if (!token) return <Navigate to="/login" replace state={signedOut ? undefined : { from: location }} />;
  if (loading || !user) return <FullPageSpinner />;
  if (onboarding) return needsOnboarding(user) ? <>{children}</> : <Navigate to="/chat" replace />;
  if (needsOnboarding(user)) return <Navigate to="/welcome" replace />;
  return <>{children}</>;
}
