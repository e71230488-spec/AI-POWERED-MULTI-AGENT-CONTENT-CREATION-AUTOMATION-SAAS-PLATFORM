const API_BASE = "/api/v1";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  tenant_id: string;
  organization_id: string;
  organization_name?: string;
  role: string;
  is_super_admin: boolean;
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("omni_access_token");
}

export function setAuthTokens(access: string, refresh: string, user: AuthUser) {
  localStorage.setItem("omni_access_token", access);
  localStorage.setItem("omni_refresh_token", refresh);
  localStorage.setItem("omni_user", JSON.stringify(user));
}

export function clearAuthTokens() {
  localStorage.removeItem("omni_access_token");
  localStorage.removeItem("omni_refresh_token");
  localStorage.removeItem("omni_user");
}

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("omni_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      message = body?.detail?.message || body?.detail || message;
    } catch {
      // keep fallback
    }
    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }
  return res.json() as Promise<T>;
}
