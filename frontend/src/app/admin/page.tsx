"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Shield,
  Users,
  DollarSign,
  AlertTriangle,
  Sliders,
  Activity,
  LogOut,
  PlusCircle,
} from "lucide-react";
import { apiRequest, clearAuthTokens, getStoredUser } from "@/lib/api";

export default function SuperAdminPage() {
  const router = useRouter();
  const [tab, setTab] = useState<"overview" | "tenants" | "plans" | "logs">("overview");
  const [overview, setOverview] = useState<any>(null);
  const [tenants, setTenants] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [sysLogs, setSysLogs] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  // Dynamic Plan Editor State
  const [planForm, setPlanForm] = useState({
    code: "growth",
    name: "Growth",
    description: "Dynamic admin-configured plan",
    monthly_price_cents: 9900,
    annual_price_cents: 95000,
    max_users: 5,
    max_workspaces: 4,
    max_niches: 10,
    monthly_ai_credits: 3000,
    max_short_form_videos: 60,
    max_long_form_videos: 10,
    storage_limit_mb: 20480,
    max_social_accounts: 10,
    stripe_price_id: "",
  });

  async function loadAdminData() {
    setError("");
    try {
      const [ov, tn, pl, sl, al] = await Promise.all([
        apiRequest("/admin/overview"),
        apiRequest("/admin/tenants"),
        apiRequest("/admin/plans"),
        apiRequest("/admin/logs/system"),
        apiRequest("/admin/logs/audit"),
      ]);
      setOverview(ov);
      setTenants(tn);
      setPlans(pl);
      setSysLogs(sl);
      setAuditLogs(al);
    } catch (err: any) {
      setError(err.message || "Super Admin access required.");
    }
  }

  useEffect(() => {
    const user = getStoredUser();
    if (!user) {
      router.push("/");
      return;
    }
    loadAdminData();
  }, [router]);

  async function toggleTenantStatus(tenantId: string, current: string) {
    const next = current === "active" ? "suspended" : "active";
    await apiRequest(`/admin/tenants/${tenantId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: next }),
    });
    setStatusMsg(`Tenant ${tenantId.slice(0, 8)} updated to ${next}.`);
    loadAdminData();
  }

  async function grantCredits(tenantId: string) {
    await apiRequest(`/admin/tenants/${tenantId}/credits`, {
      method: "POST",
      body: JSON.stringify({ credits_delta: 500, reason: "Super Admin credit adjustment" }),
    });
    setStatusMsg(`Granted +500 AI credits to tenant ${tenantId.slice(0, 8)}.`);
    loadAdminData();
  }

  async function savePlan(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/admin/plans", {
      method: "POST",
      body: JSON.stringify(planForm),
    });
    setStatusMsg(`Plan '${planForm.name}' saved.`);
    loadAdminData();
  }

  return (
    <div className="min-h-screen bg-[#05091A] text-slate-100 flex">
      <aside className="w-64 bg-[#0B122E] border-r border-slate-800 p-5 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2.5 mb-8">
            <div className="w-8 h-8 rounded-lg electric-gradient flex items-center justify-center">
              <Shield className="w-4 h-4 text-white" />
            </div>
            <div>
              <div className="font-bold text-sm">Super Admin</div>
              <div className="text-[11px] text-purple-300">Platform Control Plane</div>
            </div>
          </div>

          <nav className="space-y-1.5">
            {[
              { id: "overview", label: "Platform Overview", icon: Activity },
              { id: "tenants", label: "Client Organizations", icon: Users },
              { id: "plans", label: "Plan & Pricing Config", icon: Sliders },
              { id: "logs", label: "System & Security Logs", icon: AlertTriangle },
            ].map((item) => (
              <button
                key={item.id}
                onClick={() => setTab(item.id as any)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition ${
                  tab === item.id
                    ? "electric-gradient text-white font-medium"
                    : "text-slate-400 hover:text-white hover:bg-slate-800/50"
                }`}
              >
                <item.icon className="w-4 h-4" />
                {item.label}
              </button>
            ))}
          </nav>
        </div>

        <button
          onClick={() => {
            clearAuthTokens();
            router.push("/");
          }}
          className="flex items-center gap-2 text-xs text-slate-400 hover:text-red-300 transition"
        >
          <LogOut className="w-4 h-4" /> Sign Out
        </button>
      </aside>

      <main className="flex-1 p-8 overflow-y-auto space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold">Platform Owner Administration</h1>
          <button
            onClick={() => router.push("/dashboard")}
            className="text-xs px-3 py-2 rounded-lg border border-slate-700 hover:border-purple-500 transition"
          >
            Switch to Client Dashboard
          </button>
        </div>

        {error && (
          <div className="p-4 rounded-xl bg-red-500/15 border border-red-500/40 text-red-300 text-sm">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-sm">
            {statusMsg}
          </div>
        )}

        {tab === "overview" && overview && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: "Total Registered Clients", value: overview.total_clients, icon: Users },
              { label: "Active Organizations", value: overview.active_organizations, icon: Shield },
              { label: "Suspended Organizations", value: overview.suspended_organizations, icon: AlertTriangle },
              {
                label: "Platform Revenue",
                value: `$${(overview.total_revenue_cents / 100).toFixed(2)}`,
                icon: DollarSign,
              },
              { label: "Total Platform Users", value: overview.total_users, icon: Users },
              { label: "Total Videos Generated", value: overview.total_videos_generated, icon: Activity },
              { label: "Failed Background Jobs", value: overview.failed_workflow_jobs, icon: AlertTriangle },
            ].map((kpi) => (
              <div key={kpi.label} className="saas-card p-5">
                <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
                  <span>{kpi.label}</span>
                  <kpi.icon className="w-4 h-4 text-purple-400" />
                </div>
                <div className="text-2xl font-bold">{kpi.value}</div>
              </div>
            ))}
          </div>
        )}

        {tab === "tenants" && (
          <div className="saas-card p-6">
            <h2 className="font-semibold mb-4">Registered Client Tenants</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2">Organization</th>
                    <th>Status</th>
                    <th>Plan</th>
                    <th>AI Credits</th>
                    <th>Used</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {tenants.map((t) => (
                    <tr key={t.id}>
                      <td className="py-3 font-medium">{t.name}</td>
                      <td>
                        <span
                          className={`px-2 py-0.5 rounded-full text-xs ${
                            t.status === "active"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : "bg-red-500/15 text-red-300"
                          }`}
                        >
                          {t.status}
                        </span>
                      </td>
                      <td>{t.plan_name} ({t.subscription_status})</td>
                      <td>{t.available_credits}</td>
                      <td>{t.lifetime_used_credits}</td>
                      <td className="text-right space-x-2">
                        <button
                          onClick={() => grantCredits(t.id)}
                          className="text-xs px-2.5 py-1 rounded bg-purple-600/30 text-purple-200 hover:bg-purple-600/50"
                        >
                          +500 Credits
                        </button>
                        <button
                          onClick={() => toggleTenantStatus(t.id, t.status)}
                          className="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700"
                        >
                          {t.status === "active" ? "Suspend" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "plans" && (
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="saas-card p-6 space-y-3">
              <h2 className="font-semibold">Configured Subscription Plans</h2>
              {plans.map((p) => (
                <div key={p.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between items-center">
                  <div>
                    <div className="font-semibold">{p.name} <span className="text-xs text-slate-400">({p.code})</span></div>
                    <div className="text-xs text-slate-400 mt-1">
                      ${(p.monthly_price_cents / 100).toFixed(2)}/mo · {p.monthly_ai_credits} credits · {p.max_workspaces} workspaces · {p.max_niches} niches
                    </div>
                  </div>
                  <button
                    onClick={() => setPlanForm({ ...planForm, ...p, stripe_price_id: p.stripe_price_id || "" })}
                    className="text-xs px-3 py-1 rounded bg-slate-800 hover:bg-slate-700"
                  >
                    Edit
                  </button>
                </div>
              ))}
            </div>

            <form onSubmit={savePlan} className="saas-card p-6 space-y-3">
              <h2 className="font-semibold flex items-center gap-2">
                <PlusCircle className="w-4 h-4 text-purple-400" /> Configure / Upsert Plan
              </h2>
              <div className="grid grid-cols-2 gap-3">
                <input
                  placeholder="Code (e.g. basic)"
                  value={planForm.code}
                  onChange={(e) => setPlanForm({ ...planForm, code: e.target.value })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
                <input
                  placeholder="Display Name"
                  value={planForm.name}
                  onChange={(e) => setPlanForm({ ...planForm, name: e.target.value })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
                <input
                  type="number"
                  placeholder="Monthly cents"
                  value={planForm.monthly_price_cents}
                  onChange={(e) => setPlanForm({ ...planForm, monthly_price_cents: Number(e.target.value) })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
                <input
                  type="number"
                  placeholder="Monthly AI Credits"
                  value={planForm.monthly_ai_credits}
                  onChange={(e) => setPlanForm({ ...planForm, monthly_ai_credits: Number(e.target.value) })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
                <input
                  type="number"
                  placeholder="Max Workspaces"
                  value={planForm.max_workspaces}
                  onChange={(e) => setPlanForm({ ...planForm, max_workspaces: Number(e.target.value) })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
                <input
                  type="number"
                  placeholder="Max Niches"
                  value={planForm.max_niches}
                  onChange={(e) => setPlanForm({ ...planForm, max_niches: Number(e.target.value) })}
                  className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
                />
              </div>
              <input
                placeholder="Stripe Price ID (price_...)"
                value={planForm.stripe_price_id}
                onChange={(e) => setPlanForm({ ...planForm, stripe_price_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
              />
              <button type="submit" className="w-full py-2.5 rounded-lg electric-gradient text-sm font-semibold">
                Save Plan Configuration
              </button>
            </form>
          </div>
        )}

        {tab === "logs" && (
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="saas-card p-5 space-y-2 max-h-[520px] overflow-y-auto">
              <h2 className="font-semibold mb-2">Agent & Job Execution Logs</h2>
              {sysLogs.map((l) => (
                <div key={l.id} className="p-3 rounded-lg bg-[#0B122E] text-xs border border-slate-800">
                  <div className="flex justify-between font-medium">
                    <span>{l.agent_name} · {l.action}</span>
                    <span className={l.status === "succeeded" ? "text-emerald-400" : "text-red-400"}>{l.status}</span>
                  </div>
                  {l.error_detail && <div className="text-red-300 mt-1">{l.error_detail}</div>}
                </div>
              ))}
            </div>
            <div className="saas-card p-5 space-y-2 max-h-[520px] overflow-y-auto">
              <h2 className="font-semibold mb-2">Security Audit Logs</h2>
              {auditLogs.map((a) => (
                <div key={a.id} className="p-3 rounded-lg bg-[#0B122E] text-xs border border-slate-800">
                  <div className="flex justify-between font-medium">
                    <span>{a.action}</span>
                    <span className="text-slate-400">{a.resource_type}</span>
                  </div>
                  <div className="text-slate-400 mt-1">Tenant: {a.tenant_id || "platform"} · Actor: {a.actor_user_id || "system"}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
