/** Returns `next` only when it is a path inside the dashboard, so a link cannot send users to another site. */
export function safeNextPath(next: string | null | undefined, fallback = "/dashboard"): string {
  if (!next || !/^\/dashboard(?:[/?#]|$)/.test(next) || /[\\\u0000-\u001f]/.test(next)) return fallback;
  return next;
}
