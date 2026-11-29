/**
 * Lumina Analytics - Environment & Secrets Configuration
 * Follows DEVOPS.md Hard Rule 1 (Zero secrets in source code) & §6 (Secrets Management).
 * Uses same-origin relative /api/v1 proxy in browser so localhost and LAN IPs work without CORS/cookie issues.
 */

export function getApiBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL;
  }
  if (typeof window !== "undefined") {
    return "";
  }
  return process.env.INTERNAL_API_BASE_URL || "http://127.0.0.1:8000";
}

export const ENV = {
  NODE_ENV: process.env.NODE_ENV || "development",
  IS_PRODUCTION: process.env.NODE_ENV === "production",
  get API_BASE_URL(): string {
    return getApiBaseUrl();
  },
  API_TIMEOUT_MS: Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS) || 12000,
  APP_VERSION: "1.0.0",
};
