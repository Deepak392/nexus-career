const API_BASE_URL = (
  import.meta.env?.VITE_API_BASE_URL ||
  "http://localhost:8000/api/v1"
).replace(/\/$/, "");

export type LoginRole = "STUDENT" | "ALUMNI" | "RECRUITER";

export interface AlumniRegistrationDetails {
  department: string;
  degree_programme: string;
  graduation_year: number;
}

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  role: string;
  is_verified: boolean;
}

interface TokenPair {
  access: string;
  refresh: string;
}

export class ApiError extends Error {
  public readonly payload: unknown;
  public readonly status: number;

  constructor(payload: unknown, status: number) {
    super(getApiErrorMessage(payload));
    this.name = "ApiError";
    this.payload = payload;
    this.status = status;
  }
}

export class RegistrationSignInError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "RegistrationSignInError";
  }
}

const ACCESS_KEY = "nexus_access_token";
const REFRESH_KEY = "nexus_refresh_token";
const SESSION_ENDED = "nexus-session-ended";

let sessionVersion = 0;
let refreshing: { version: number; result: Promise<string | null> } | null = null;

export function onSessionEnded(listener: () => void): () => void {
  window.addEventListener(SESSION_ENDED, listener);
  return () => window.removeEventListener(SESSION_ENDED, listener);
}

export function getAccessToken(): string | null {
  return sessionStorage.getItem(ACCESS_KEY);
}

function getRefreshToken(): string | null {
  return sessionStorage.getItem(REFRESH_KEY);
}

function saveTokens(tokens: TokenPair): void {
  sessionStorage.setItem(ACCESS_KEY, tokens.access);
  sessionStorage.setItem(REFRESH_KEY, tokens.refresh);
}

export function clearAuthTokens(): void {
  sessionVersion += 1;
  sessionStorage.removeItem(ACCESS_KEY);
  sessionStorage.removeItem(REFRESH_KEY);
  window.dispatchEvent(new Event(SESSION_ENDED));
}

export function getApiErrorMessage(payload: unknown): string {
  if (payload instanceof Error) {
    return payload.message;
  }
  if (typeof payload === "string") {
    return payload;
  }
  if (payload && typeof payload === "object") {
    const data = payload as Record<string, unknown>;
    if (typeof data.detail === "string") {
      return data.detail;
    }
    return Object.entries(data)
      .map(([field, value]) => {
        const message = Array.isArray(value) ? value.join(", ") : String(value);
        return `${field}: ${message}`;
      })
      .join(" | ");
  }
  return "Something went wrong. Please try again.";
}

async function readResponse<T>(response: Response): Promise<T> {
  const data =
    response.status === 204 || response.status === 205
      ? null
      : await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(data, response.status);
  }
  return data as T;
}

async function fetchApi(path: string, options: RequestInit): Promise<Response> {
  try {
    return await fetch(API_BASE_URL + path, options);
  } catch {
    throw new Error("Cannot connect to the Nexus Career backend. Try again shortly.");
  }
}

function refreshAccessToken(version: number, rejectedToken: string | null): Promise<string | null> {
  if (version !== sessionVersion) return Promise.resolve(null);
  const currentToken = getAccessToken();
  if (currentToken && currentToken !== rejectedToken) return Promise.resolve(currentToken);
  if (refreshing?.version === version) return refreshing.result;

  const refresh = getRefreshToken();
  if (!refresh) {
    clearAuthTokens();
    return Promise.resolve(null);
  }

  const result = fetchApi("/auth/refresh/", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ refresh }),
  }).then(async (response) => {
    if (version !== sessionVersion) return null;
    if ([400, 401, 403].includes(response.status)) {
      clearAuthTokens();
      return null;
    }
    const tokens = await readResponse<TokenPair>(response);
    if (version !== sessionVersion) return null;
    saveTokens(tokens);
    return tokens.access;
  }).finally(() => {
    if (refreshing?.version === version) refreshing = null;
  });

  refreshing = { version, result };
  return result;
}

async function request(
  path: string,
  options: RequestInit,
  accept: string,
  token?: string,
  retryOnUnauthorized = true,
): Promise<Response> {
  const version = sessionVersion;
  const headers = new Headers(options.headers);
  headers.set("Accept", accept);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetchApi(path, { ...options, headers });
  if (response.status === 401 && token && retryOnUnauthorized) {
    const refreshedToken = await refreshAccessToken(version, token);
    if (refreshedToken && version === sessionVersion) {
      headers.set("Authorization", `Bearer ${refreshedToken}`);
      const retried = await fetchApi(path, { ...options, headers });
      if (retried.status === 401 && version === sessionVersion && getAccessToken() === refreshedToken) {
        clearAuthTokens();
      }
      return retried;
    }
  }
  return response;
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
  retryOnUnauthorized = true,
): Promise<T> {
  const response = await request(path, options, "application/json", token, retryOnUnauthorized);
  return readResponse<T>(response);
}

function requireAccessToken(): string {
  const token = getAccessToken();
  if (!token) throw new Error("Please sign in to continue.");
  return token;
}

export async function authenticatedRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  return apiRequest<T>(path, options, requireAccessToken());
}

export async function authenticatedBlobRequest(path: string): Promise<Blob> {
  const response = await request(path, {}, "application/pdf", requireAccessToken());
  if (!response.ok) await readResponse(response);
  return response.blob();
}

export async function login(username: string, password: string): Promise<AuthUser> {
  const tokens = await apiRequest<TokenPair>("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  sessionVersion += 1;
  saveTokens(tokens);
  try {
    return await getCurrentUser();
  } catch (error) {
    clearAuthTokens();
    throw error;
  }
}

export async function register(
  username: string,
  email: string,
  password: string,
  role: LoginRole,
  alumniDetails?: AlumniRegistrationDetails
): Promise<AuthUser> {
  if (role === "ALUMNI" && !alumniDetails) {
    throw new Error("Alumni registration requires graduation details.");
  }

  const registrationPayload = {
    username,
    email,
    password,
    role,
    ...(role === "ALUMNI" ? alumniDetails : {}),
  };

  const createdUser = await apiRequest<AuthUser>("/auth/register/", {
    method: "POST",
    body: JSON.stringify(registrationPayload),
  });

  if (createdUser.role !== role) {
    throw new Error("The server created an account with an unexpected role. Please contact support.");
  }

  try {
    const authenticatedUser = await login(username, password);

    if (authenticatedUser.role !== role) {
      await logout();
      throw new RegistrationSignInError(
        `Your account was created, but automatic sign-in returned the role "${authenticatedUser.role}" instead of "${role}". Please sign in using the correct account type.`
      );
    }

    return authenticatedUser;
  } catch (error) {
    if (error instanceof RegistrationSignInError) {
      throw error;
    }

    clearAuthTokens();
    throw new RegistrationSignInError(
      `Your ${role.toLowerCase()} account was created successfully, but automatic sign-in failed. Please sign in using your new credentials.`
    );
  }
}

export async function getCurrentUser(): Promise<AuthUser> {
  if (!getAccessToken() && getRefreshToken()) {
    const refreshed = await refreshAccessToken(sessionVersion, null);
    if (!refreshed) {
      throw new Error("Your session has expired. Please log in again.");
    }
  }
  const token = getAccessToken();
  if (!token) {
    throw new Error("You are not logged in.");
  }
  return apiRequest<AuthUser>("/auth/me/", {}, token);
}

export async function logout(): Promise<void> {
  const access = getAccessToken();
  const refresh = getRefreshToken();
  clearAuthTokens();
  try {
    if (access && refresh) {
      await apiRequest(
        "/auth/logout/",
        {
          method: "POST",
          body: JSON.stringify({ refresh }),
        },
        access,
        false
      );
    }
  } catch {
    // Always clear the local session, even if the backend is unavailable.
  }
}


export async function requestPasswordReset(email: string): Promise<void> {
  await apiRequest<{ detail: string }>("/auth/password-reset/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(
  uid: string,
  token: string,
  newPassword: string
): Promise<void> {
  await apiRequest<{ detail: string }>("/auth/password-reset/confirm/", {
    method: "POST",
    body: JSON.stringify({
      uid,
      token,
      new_password: newPassword,
    }),
  });
}

export function resendStudentVerification(): Promise<{ detail: string }> {
  return authenticatedRequest("/auth/verify-email/resend/", { method: "POST" });
}

export function confirmStudentEmail(uid: string, token: string): Promise<void> {
  return apiRequest("/auth/verify-email/", {
    method: "POST",
    body: JSON.stringify({ uid, token }),
  });
}
