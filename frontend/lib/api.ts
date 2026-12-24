const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000/api/v1";

const TOKEN_KEY = "jobhunter_token";

export class ApiError extends Error {
  status: number;
  code: string;
  fields: Record<string, string>;

  constructor(status: number, detail: string, code = "HTTP_ERROR", fields: Record<string, string> = {}) {
    super(detail);
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  window.localStorage.removeItem(TOKEN_KEY);
}

function appBasePath(): string {
  if (typeof window === "undefined") return "";
  // GitHub Pages sert l'app sous /jobhunter-ai-spain ; localhost et tunnel sous /.
  const match = window.location.pathname.match(/^\/jobhunter-ai-spain(\/|$)/);
  return match ? "/jobhunter-ai-spain" : "";
}

function redirectToLogin(): void {
  if (typeof window === "undefined") return;
  const loginPath = `${appBasePath()}/login`;
  if (window.location.pathname !== loginPath && window.location.pathname !== `${loginPath}/`) {
    window.location.href = loginPath;
  }
}

type ApiOptions = Omit<RequestInit, "body"> & {
  json?: unknown;
  body?: BodyInit | null;
  auth?: boolean;
};

export async function api<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { json, auth = true, headers, ...rest } = options;
  const finalHeaders = new Headers(headers);
  if (json !== undefined) finalHeaders.set("Content-Type", "application/json");

  const token = getToken();
  if (auth && token) finalHeaders.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...rest,
      headers: finalHeaders,
      body: json !== undefined ? JSON.stringify(json) : (options.body ?? undefined),
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      "Serveur injoignable. Démarrez le backend (scripts\\start_local.ps1), puis réessayez.",
      "NETWORK_ERROR",
    );
  }

  if (response.status === 401) {
    clearToken();
    redirectToLogin();
    throw new ApiError(401, "Session expirée. Reconnectez-vous.", "AUTH_INVALID");
  }

  if (!response.ok) {
    let detail = `Erreur HTTP ${response.status}`;
    let code = "HTTP_ERROR";
    let fields: Record<string, string> = {};
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
      code = payload.code ?? code;
      fields = payload.fields ?? {};
    } catch {
      /* réponse non JSON */
    }
    throw new ApiError(response.status, detail, code, fields);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export async function login(email: string, password: string): Promise<void> {
  const body = new URLSearchParams({ username: email, password });
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
  } catch {
    throw new ApiError(
      0,
      "Serveur injoignable. Démarrez le backend (scripts\\start_local.ps1), puis réessayez.",
      "NETWORK_ERROR",
    );
  }
  if (!response.ok) {
    let detail = "Identifiants incorrects.";
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(response.status, detail, "AUTH_INVALID");
  }
  const payload = (await response.json()) as { access_token: string };
  setToken(payload.access_token);
}

export async function register(email: string, password: string, fullName: string): Promise<void> {
  await api("/auth/register", {
    method: "POST",
    auth: false,
    json: { email, password, full_name: fullName || null },
  });
}

export function downloadUrl(path: string): string {
  return `${BASE_URL}${path}`;
}

export async function downloadDocument(id: string, filename: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${BASE_URL}/documents/${id}/download`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new ApiError(response.status, "Téléchargement impossible.");
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}