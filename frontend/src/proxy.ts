import { NextResponse, type NextRequest } from "next/server";

import { AUTH_COOKIE, ROLE_HOME } from "@/lib/constants";
import type { UserRole } from "@/types/api";

const AREA_ROLE: Record<string, UserRole> = {
  "/student": "student",
  "/teacher": "teacher",
  "/admin": "admin",
};

type Claims = { role?: UserRole; exp?: number };

function readClaims(token: string): Claims | null {
  try {
    const part = (token.split(".")[1] ?? "").replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, "="))) as Claims;
  } catch {
    return null;
  }
}

/**
 * Fast redirects for the role areas, so a wrong URL never renders a page shell.
 * This only reads the token; it does not trust it. FastAPI checks every request.
 */
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const area = Object.keys(AREA_ROLE).find(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
  if (!area) return NextResponse.next();

  const token = request.cookies.get(AUTH_COOKIE)?.value;
  const claims = token ? readClaims(token) : null;
  if (!claims?.exp || claims.exp * 1000 <= Date.now()) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname + request.nextUrl.search);
    return NextResponse.redirect(login);
  }
  if (claims.role !== AREA_ROLE[area]) {
    const home = claims.role && claims.role in ROLE_HOME ? ROLE_HOME[claims.role] : "/";
    return NextResponse.redirect(new URL(home, request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/student/:path*", "/teacher/:path*", "/admin/:path*"],
};
