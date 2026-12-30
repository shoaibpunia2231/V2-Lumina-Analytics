import { NextResponse, type NextRequest } from "next/server";

/**
 * Sends visitors without a session cookie to the sign-in page before any dashboard page is served.
 * This is only a fast first check: the API validates the session and the role on every request.
 */
const SESSION_COOKIE = process.env.SESSION_COOKIE_NAME || "lumina_session";

/** With the API on another host its cookie is not visible here; the dashboard shell then does the check. */
function apiIsOnAnotherHost(request: NextRequest): boolean {
  const api = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!api) return false;
  try {
    return new URL(api).hostname !== request.nextUrl.hostname;
  } catch {
    return false;
  }
}

export function proxy(request: NextRequest) {
  if (request.cookies.has(SESSION_COOKIE) || apiIsOnAnotherHost(request)) return NextResponse.next();
  const target = request.nextUrl.pathname + request.nextUrl.search;
  const url = new URL("/sign-in", request.url);
  if (target.startsWith("/dashboard") && target !== "/dashboard") url.searchParams.set("next", target);
  return NextResponse.redirect(url);
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    // Short addresses rewritten to dashboard pages in next.config.ts
    "/(quality|datasets|etl|eda|statistics|ml|anomaly|forecasting|insights|summary|ask|reports|jobs|billing|settings)",
  ],
};
