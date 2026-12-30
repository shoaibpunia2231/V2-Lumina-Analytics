import { NextResponse } from "next/server";
import { ENV } from "@/lib/config/env";

/**
 * Platform Health Check Endpoint
 * Mandated by DEVOPS.md §8.1 & Review Gate 7.
 * Used by load balancers, container orchestrators, and monitoring probes.
 */
export async function GET() {
  const startTime = Date.now();
  let backendStatus: "connected" | "unreachable" = "unreachable";
  let backendLatencyMs: number | null = null;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 1500);

    const beStart = Date.now();
    const res = await fetch(`${ENV.API_BASE_URL}/api/v1/health`, {
      method: "GET",
      signal: controller.signal,
    }).catch(() => null);
    clearTimeout(timeoutId);

    if (res && res.ok) {
      backendStatus = "connected";
      backendLatencyMs = Date.now() - beStart;
    }
  } catch {
    backendStatus = "unreachable";
  }

  // Public endpoint: only what a load balancer needs, no addresses, versions or memory figures.
  const healthData = {
    status: "healthy",
    timestamp: new Date().toISOString(),
    responseTimeMs: Date.now() - startTime,
    backend: { status: backendStatus, latencyMs: backendLatencyMs },
  };

  return NextResponse.json(healthData, {
    status: 200,
    headers: {
      "Cache-Control": "no-store, no-cache, must-revalidate",
    },
  });
}
