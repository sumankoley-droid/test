// Browser-side API calls. Same-origin requests to /api/v1/*, which Next.js proxies to FastAPI;
// the httpOnly auth cookie rides along automatically.
import { ApiError, toApiError } from "./errors";

type Options = Omit<RequestInit, "body"> & { json?: unknown; body?: BodyInit };

export async function api<T = void>(path: string, options: Options = {}): Promise<T> {
  const { json, headers, body, ...init } = options;
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: "same-origin",
    headers: json !== undefined ? { "Content-Type": "application/json", ...headers } : headers,
    body: json !== undefined ? JSON.stringify(json) : body,
  });
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Could not reach the server. Please try again.";
}

export { ApiError };
