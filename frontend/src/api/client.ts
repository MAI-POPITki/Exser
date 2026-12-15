import { authStorage } from "./authStorage";
import type { ApiErrorPayload, TokenResponse } from "../types";

function resolveApiBaseUrl(raw?: string): string {
  if (!raw || !raw.trim()) {
    return "http://localhost:8000/api/v1";
  }
  let url = raw.trim().replace(/\/$/, "");
  if (!url.startsWith("http://") && !url.startsWith("https://")) {
    url = `https://${url}`;
  }
  if (!url.endsWith("/api/v1")) {
    url = `${url}/api/v1`;
  }
  return url;
}

export const API_BASE_URL = resolveApiBaseUrl(import.meta.env.VITE_API_URL);

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, detail: string, code: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const previous = authStorage.getAccessToken();
  if (!previous) {
    return null;
  }

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: { "X-Exser-Client": "web" },
        });
        if (previous !== authStorage.getAccessToken())
          return authStorage.getAccessToken();
        if (!res.ok) {
          authStorage.clear();
          return null;
        }
        const data = (await res.json()) as TokenResponse;
        authStorage.setTokens(data.access_token);
        return data.access_token;
      } catch {
        authStorage.clear();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }

  return refreshPromise;
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  params?: Record<string, string | number | boolean | undefined | null>;
  auth?: boolean;
  responseType?: "blob";
}

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>,
): string {
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${API_BASE_URL}${cleanPath}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    body,
    params,
    auth = false,
    headers = {},
    responseType,
    ...rest
  } = options;
  const url = buildUrl(path, params);

  const makeFetch = async (token: string | null) => {
    const finalHeaders: Record<string, string> = {
      "X-Exser-Client": "web",
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(headers as Record<string, string>),
    };
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }

    return fetch(url, {
      ...rest,
      credentials: "include",
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  };

  let token = auth ? authStorage.getAccessToken() : null;
  let response = await makeFetch(token);

  if (response.status === 401 && token && !path.startsWith("/auth/")) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      token = newToken;
      response = await makeFetch(token);
    }
  }

  if (!response.ok) {
    let detail = "Ошибка запроса к серверу";
    let code = `HTTP_${response.status}`;
    try {
      const errData = (await response.json()) as Partial<ApiErrorPayload>;
      if (errData.detail) detail = errData.detail;
      if (errData.code) code = errData.code;
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(response.status, detail, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await (responseType === "blob"
    ? response.blob()
    : response.json())) as T;
}
