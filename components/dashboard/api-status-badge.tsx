"use client";

import * as React from "react";

interface ApiStatusBadgeProps {
  isLive?: boolean;
  latencyMs?: number;
  onRefresh?: () => void;
  className?: string;
}

/**
 * Intentionally hidden from the dashboard UI so internal backend/API key status
 * is never exposed to end users.
 */
export function ApiStatusBadge(_props: ApiStatusBadgeProps) {
  return null;
}
