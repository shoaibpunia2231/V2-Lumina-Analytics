import type { NextConfig } from "next";
import os from "os";

const apiBackendUrl = process.env.INTERNAL_API_BASE_URL || "http://127.0.0.1:8000";

function getDynamicLanDevOrigins(): string[] {
  const origins = new Set<string>(["localhost", "127.0.0.1"]);

  // Auto-detect all active local IPv4 addresses on this machine
  const nets = os.networkInterfaces();
  for (const name of Object.keys(nets)) {
    for (const net of nets[name] || []) {
      if (net.family === "IPv4" && !net.internal && net.address) {
        origins.add(net.address);
      }
    }
  }

  // Common DHCP host suffixes as lightweight fallback
  for (let i = 2; i <= 30; i++) {
    origins.add(`192.168.1.${i}`);
    origins.add(`192.168.0.${i}`);
  }

  return Array.from(origins);
}

/**
 * Next.js puts small inline scripts in statically rendered pages, so script-src needs
 * 'unsafe-inline' unless every page is rendered per request with a nonce. Scripts from other
 * origins and eval stay blocked in production; development tools need eval and a websocket.
 */
function contentSecurityPolicy(): string {
  const dev = process.env.NODE_ENV !== "production";
  const api = process.env.NEXT_PUBLIC_API_BASE_URL;
  const connect = ["'self'", ...(api ? [new URL(api).origin] : []), ...(dev ? ["ws:", "http://localhost:*", "http://127.0.0.1:*"] : [])];
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src ${connect.join(" ")}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

const nextConfig: NextConfig = {
  poweredByHeader: false,
  experimental: {
    optimizePackageImports: ["lucide-react"],
  },
  allowedDevOrigins: getDynamicLanDevOrigins(),
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
          { key: "Content-Security-Policy", value: contentSecurityPolicy() },
        ],
      },
    ];
  },
  async rewrites() {
    return [
      { source: "/api/v1/:path*", destination: `${apiBackendUrl}/api/v1/:path*` },
      { source: "/quality", destination: "/dashboard/data-quality" },
      { source: "/dashboard/quality", destination: "/dashboard/data-quality" },
      { source: "/datasets", destination: "/dashboard/datasets" },
      { source: "/etl", destination: "/dashboard/etl" },
      { source: "/eda", destination: "/dashboard/exploration" },
      { source: "/statistics", destination: "/dashboard/statistics" },
      { source: "/ml", destination: "/dashboard/machine-learning" },
      { source: "/anomaly", destination: "/dashboard/anomalies" },
      { source: "/forecasting", destination: "/dashboard/forecasting" },
      { source: "/insights", destination: "/dashboard/ai-insights" },
      { source: "/summary", destination: "/dashboard/executive-summary" },
      { source: "/ask", destination: "/dashboard/ask-data" },
      { source: "/reports", destination: "/dashboard/reports" },
      { source: "/jobs", destination: "/dashboard/jobs" },
      { source: "/billing", destination: "/dashboard/billing" },
      { source: "/settings", destination: "/dashboard/settings" },
    ];
  },
};

export default nextConfig;
