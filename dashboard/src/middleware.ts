import { NextRequest, NextResponse } from "next/server";

// Optional HTTP Basic auth gate for the whole dashboard (pages AND the /api proxy,
// which attaches the backend API key). Enabled when DASHBOARD_USER and
// DASHBOARD_PASSWORD are set; the production compose file makes them mandatory.
// /healthz stays open so container health checks work without credentials.

function timingSafeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export function middleware(req: NextRequest) {
  // Dynamic keys on purpose: `process.env.NAME` is inlined at BUILD time in the
  // edge runtime (so a runtime-provided password would be ignored). Reading via a
  // variable key keeps the lookup at request time.
  const env = process.env as Record<string, string | undefined>;
  const key = (n: string) => env[n];
  const user = key("DASHBOARD_USER");
  const pass = key("DASHBOARD_PASSWORD");
  if (!user || !pass) return NextResponse.next();
  if (req.nextUrl.pathname === "/healthz") return NextResponse.next();

  const header = req.headers.get("authorization") || "";
  if (header.startsWith("Basic ")) {
    try {
      const decoded = atob(header.slice(6));
      const idx = decoded.indexOf(":");
      const u = decoded.slice(0, idx);
      const p = decoded.slice(idx + 1);
      if (idx >= 0 && timingSafeEqual(u, user) && timingSafeEqual(p, pass)) {
        return NextResponse.next();
      }
    } catch {
      /* fall through to 401 */
    }
  }
  return new NextResponse("Authentication required", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="LLM Eval Dashboard"' },
  });
}

export const config = { matcher: "/((?!_next/static|_next/image|favicon.ico).*)" };
