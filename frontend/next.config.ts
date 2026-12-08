import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Local LLM calls can take longer than the default 30s proxy limit.
  experimental: { proxyTimeout: 90_000 },
  // The browser only talks to this origin; /api/* is forwarded to the FastAPI backend.
  async rewrites() {
    const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8020";
    return [{ source: "/api/:path*", destination: `${backend}/:path*` }];
  },
};

export default nextConfig;
