import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "OmniStudio AI — Multi-Agent Content Creation & Automation SaaS",
  description:
    "Enterprise multi-tenant AI content agency platform powered by LangGraph, FFmpeg, and multi-platform social automation.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
