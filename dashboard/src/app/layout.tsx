import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "LLM Evaluation Dashboard",
  description: "Production-grade LLM Evaluation & Quality-Gate Platform",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          padding: 0,
          fontFamily:
            '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
          background: "#f8f9fa",
          color: "#212529",
        }}
      >
        <nav
          style={{
            display: "flex",
            alignItems: "center",
            gap: "24px",
            padding: "12px 24px",
            background: "#1a1a2e",
            color: "#fff",
            boxShadow: "0 2px 4px rgba(0,0,0,0.1)",
          }}
        >
          <strong style={{ fontSize: "18px" }}>🔍 LLM Eval</strong>
          <Link href="/" style={{ color: "#e0e0e0", textDecoration: "none" }}>
            Overview
          </Link>
          <Link
            href="/runs"
            style={{ color: "#e0e0e0", textDecoration: "none" }}
          >
            Runs
          </Link>
          <Link
            href="/jobs"
            style={{ color: "#e0e0e0", textDecoration: "none" }}
          >
            Jobs
          </Link>
          <Link
            href="/gates"
            style={{ color: "#e0e0e0", textDecoration: "none" }}
          >
            Quality Gates
          </Link>
          <Link
            href="/baselines"
            style={{ color: "#e0e0e0", textDecoration: "none" }}
          >
            Baselines
          </Link>
          <Link
            href="/profiles"
            style={{ color: "#e0e0e0", textDecoration: "none" }}
          >
            Profiles
          </Link>
        </nav>
        <main style={{ maxWidth: "1200px", margin: "0 auto", padding: "24px" }}>
          {children}
        </main>
      </body>
    </html>
  );
}
