import type { NextConfig } from "next";

// The browser only ever talks to Next.js. Requests to /api/* are proxied to FastAPI, so the
// auth cookie is first-party and no CORS setup is needed.
// Rewrites are fixed at build time. 127.0.0.1 (not "localhost") because Node may resolve
// localhost to IPv6 ::1 while uvicorn listens on IPv4 only.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
