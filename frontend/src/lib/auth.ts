import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import { AUTH_COOKIE, ROLE_HOME } from "@/lib/constants";
import type { User, UserRole } from "@/types/api";

/** The logged-in user, or null. Cached for the duration of one request. */
export const getCurrentUser = cache(async (): Promise<User | null> => {
  if (!(await cookies()).get(AUTH_COOKIE)) return null;
  try {
    return await serverApi<User>("/users/me");
  } catch (error) {
    if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return null;
    throw error;
  }
});

/** For role-area layouts: send anyone else to login or to their own area. */
export async function requireUser(role: UserRole): Promise<User> {
  const user = await getCurrentUser();
  if (!user) redirect("/login");
  if (user.role !== role) redirect(ROLE_HOME[user.role]);
  return user;
}
