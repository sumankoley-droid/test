// Server-side API calls (server components). Calls FastAPI directly and forwards the user's
// auth cookie as a bearer token.
import "server-only";

import { cookies } from "next/headers";

import { AUTH_COOKIE } from "@/lib/constants";

import { toApiError } from "./errors";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export async function serverApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = (await cookies()).get(AUTH_COOKIE)?.value;
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${BACKEND_URL}/api/v1${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!response.ok) throw await toApiError(response);
  return (await response.json()) as T;
}
