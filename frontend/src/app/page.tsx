"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles, ShieldCheck, Layers, Video, CheckCircle2, ArrowRight } from "lucide-react";
import { apiRequest, setAuthTokens } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("register");
  const [orgName, setOrgName] = useState("");
  const [industry, setIndustry] = useState("SaaS & Technology");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = mode === "register" ? "/auth/register" : "/auth/login";
      const body =
        mode === "register"
          ? { organization_name: orgName, industry, full_name: fullName, email, password }
          : { email, password };
      const res = await apiRequest(endpoint, { method: "POST", body: JSON.stringify(body) });
      setAuthTokens(res.access_token, res.refresh_token, res.user);
      router.push(res.user.is_super_admin ? "/admin" : "/dashboard");
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#05091A] text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 px-6 py-4 flex items-center justify-between max-w-7xl w-full mx-auto">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl electric-gradient flex items-center justify-center shadow-lg shadow-purple-600/30">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div>
            <span className="font-bold text-lg tracking-tight">OmniStudio AI</span>
            <span className="ml-2 text-xs px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300 border border-purple-500/30">
              Enterprise Multi-Agent SaaS
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => router.push("/dashboard")}
            className="text-sm text-slate-300 hover:text-white transition"
          >
            Client Workspace
          </button>
          <button
            onClick={() => router.push("/admin")}
            className="text-sm px-3 py-1.5 rounded-lg border border-purple-500/40 text-purple-300 hover:bg-purple-500/10 transition"
          >
            Super Admin Portal
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-12 grid lg:grid-cols-12 gap-10 items-center">
        <div className="lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-950/80 border border-purple-500/30 text-purple-300 text-xs font-medium">
            <Layers className="w-3.5 h-3.5" /> LangGraph 5-Agent Content Production Pipeline
          </div>
          <h1 className="text-4xl lg:text-5xl font-extrabold leading-tight tracking-tight">
            Your Automated Digital{" "}
            <span className="bg-gradient-to-r from-purple-400 to-indigo-400 bg-clip-text text-transparent">
              AI Content Agency
            </span>
          </h1>
          <p className="text-slate-300 text-lg max-w-2xl">
            Isolated multi-tenant workspaces where specialized AI agents research viral topics, analyze competitors,
            generate short &amp; long-form avatar videos, run FFmpeg post-production, require human approval, and publish
            across YouTube, Instagram, Facebook, TikTok, and LinkedIn.
          </p>

          <div className="grid sm:grid-cols-2 gap-4 pt-2">
            {[
              { icon: ShieldCheck, title: "Strict Tenant Isolation", desc: "Per-tenant RBAC, Fernet encrypted API vaults, and PostgreSQL RLS." },
              { icon: Video, title: "Short & Long-Form Pipelines", desc: "9:16 Reels/Shorts/TikTok and 16:9 chaptered YouTube productions." },
              { icon: Sparkles, title: "5 LangGraph Agents + HITL", desc: "Checkpointed workflow with mandatory human approval before publish." },
              { icon: CheckCircle2, title: "FFmpeg Automated Editing", desc: "Silence removal, loudnorm audio, SRT captions, thumbnails & branding." },
            ].map((item) => (
              <div key={item.title} className="saas-card p-4 flex gap-3">
                <item.icon className="w-5 h-5 text-purple-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold text-sm">{item.title}</div>
                  <div className="text-xs text-slate-400 mt-1">{item.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="saas-card p-7 border-purple-500/25">
            <div className="flex gap-2 mb-6 p-1 rounded-xl bg-[#0B122E] border border-slate-800">
              <button
                type="button"
                onClick={() => setMode("register")}
                className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                  mode === "register" ? "electric-gradient text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                Create Client Workspace
              </button>
              <button
                type="button"
                onClick={() => setMode("login")}
                className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                  mode === "login" ? "electric-gradient text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                Sign In
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 text-xs">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1">Organization / Agency Name</label>
                    <input
                      required
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="Acme Media Group"
                      className="w-full px-3.5 py-2.5 rounded-lg bg-[#05091A] border border-slate-700 text-sm focus:outline-none focus:border-purple-500"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-slate-300 mb-1">Your Name</label>
                      <input
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Alex Rivera"
                        className="w-full px-3.5 py-2.5 rounded-lg bg-[#05091A] border border-slate-700 text-sm focus:outline-none focus:border-purple-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-300 mb-1">Industry</label>
                      <input
                        value={industry}
                        onChange={(e) => setIndustry(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-lg bg-[#05091A] border border-slate-700 text-sm focus:outline-none focus:border-purple-500"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Work Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="founder@acmemedia.com"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#05091A] border border-slate-700 text-sm focus:outline-none focus:border-purple-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#05091A] border border-slate-700 text-sm focus:outline-none focus:border-purple-500"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-lg electric-gradient text-white font-semibold text-sm flex items-center justify-center gap-2 hover:opacity-95 transition disabled:opacity-60"
              >
                {loading
                  ? "Authenticating..."
                  : mode === "register"
                  ? "Launch 14-Day Free Trial Workspace"
                  : "Sign In to Workspace"}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
