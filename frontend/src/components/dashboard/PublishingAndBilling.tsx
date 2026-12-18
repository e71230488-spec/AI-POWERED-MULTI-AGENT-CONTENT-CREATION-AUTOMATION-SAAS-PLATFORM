"use client";

import { useState } from "react";
import { apiRequest } from "@/lib/api";
import { Share2, Calendar, CreditCard, KeyRound, UserPlus, Bell, BarChart3 } from "lucide-react";

interface Props {
  activeModule: string;
  socialAccounts: any[];
  calendarItems: any[];
  approvals: any[];
  plans: any[];
  subscription: any;
  invoices: any[];
  credentials: any[];
  team: any[];
  notifications: any[];
  analytics: any;
  onRefresh: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function PublishingAndBilling({
  activeModule,
  socialAccounts,
  calendarItems,
  approvals,
  plans,
  subscription,
  invoices,
  credentials,
  team,
  notifications,
  analytics,
  onRefresh,
  onNotify,
}: Props) {
  const [pubApprovalId, setPubApprovalId] = useState(approvals.find((a) => a.status === "approved")?.id || "");
  const [pubPlatform, setPubPlatform] = useState("youtube");
  const [pubMode, setPubMode] = useState("manual_handoff");
  const [pubTitle, setPubTitle] = useState("");
  const [pubCaption, setPubCaption] = useState("");

  const [credProvider, setCredProvider] = useState("openai");
  const [credKey, setCredKey] = useState("");

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [invitePass, setInvitePass] = useState("");
  const [inviteRole, setInviteRole] = useState("content_manager");

  async function startOAuth(platform: string) {
    try {
      const res = await apiRequest(`/social/oauth/${platform}/authorize`);
      window.open(res.authorization_url, "_blank");
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function schedulePost(e: React.FormEvent) {
    e.preventDefault();
    const ap = approvals.find((a) => a.id === pubApprovalId);
    if (!ap) {
      onNotify("Select an approved video first.", true);
      return;
    }
    try {
      await apiRequest("/publishing/schedule", {
        method: "POST",
        body: JSON.stringify({
          edited_video_id: ap.edited_video_id,
          approval_request_id: ap.id,
          platform: pubPlatform,
          publish_mode: pubMode,
          title: pubTitle,
          caption: pubCaption,
        }),
      });
      onNotify("Publishing job created.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function saveCredential(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/settings/ai-credentials", {
        method: "PUT",
        body: JSON.stringify({ provider_name: credProvider, api_key: credKey }),
      });
      setCredKey("");
      onNotify("Credential encrypted and stored.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function inviteMember(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/team/members", {
        method: "POST",
        body: JSON.stringify({
          email: inviteEmail,
          full_name: inviteName,
          password: invitePass,
          role_name: inviteRole,
        }),
      });
      setInviteEmail("");
      setInviteName("");
      setInvitePass("");
      onNotify("Team member invited.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function markRead(id: string) {
    await apiRequest(`/notifications/${id}/read`, { method: "PATCH" });
    onRefresh();
  }

  if (activeModule === "social") {
    return (
      <div className="space-y-6">
        <div className="saas-card p-6">
          <h3 className="font-semibold mb-3 flex items-center gap-2"><Share2 className="w-4 h-4 text-purple-400" /> Connect Official Social Accounts</h3>
          <div className="flex flex-wrap gap-3">
            {["youtube", "instagram", "facebook", "tiktok", "linkedin"].map((p) => (
              <button key={p} onClick={() => startOAuth(p)} className="px-4 py-2 rounded-lg bg-[#0B122E] border border-purple-500/40 hover:bg-purple-500/15 text-sm capitalize">
                Connect {p} OAuth
              </button>
            ))}
          </div>
        </div>
        <div className="saas-card p-6 space-y-2">
          <h4 className="font-semibold text-sm">Connected Accounts</h4>
          {socialAccounts.map((a) => (
            <div key={a.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between text-sm">
              <span>{a.platform} — {a.account_name}</span>
              <span className="text-emerald-300 text-xs">{a.status}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeModule === "calendar") {
    const approvedList = approvals.filter((a) => a.status === "approved");
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={schedulePost} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Calendar className="w-4 h-4 text-purple-400" /> Schedule Approved Content</h3>
          <select value={pubApprovalId} onChange={(e) => setPubApprovalId(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            <option value="">Select approved item...</option>
            {approvedList.map((a) => <option key={a.id} value={a.id}>Video {a.edited_video_id.slice(0, 8)}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <select value={pubPlatform} onChange={(e) => setPubPlatform(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="facebook">Facebook</option>
              <option value="tiktok">TikTok</option>
              <option value="linkedin">LinkedIn</option>
            </select>
            <select value={pubMode} onChange={(e) => setPubMode(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              <option value="manual_handoff">Manual Publishing Package</option>
              <option value="immediate">Immediate Official API</option>
              <option value="scheduled">Scheduled Queue</option>
            </select>
          </div>
          <input required placeholder="Post Title" value={pubTitle} onChange={(e) => setPubTitle(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <textarea rows={3} placeholder="Caption" value={pubCaption} onChange={(e) => setPubCaption(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Schedule / Publish</button>
        </form>

        <div className="saas-card p-6 space-y-3">
          <h3 className="font-semibold">Publishing Calendar &amp; History</h3>
          {calendarItems.map((c) => (
            <div key={c.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 text-xs space-y-1">
              <div className="flex justify-between font-medium text-sm">
                <span>{c.title} ({c.platform})</span>
                <span className="text-purple-300">{c.status}</span>
              </div>
              {c.published_url && <a href={c.published_url} target="_blank" rel="noreferrer" className="text-emerald-400 underline">{c.published_url}</a>}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeModule === "analytics") {
    return (
      <div className="saas-card p-6 space-y-4">
        <h3 className="font-semibold flex items-center gap-2"><BarChart3 className="w-4 h-4 text-purple-400" /> Workspace Analytics &amp; Reports</h3>
        <pre className="p-4 rounded-xl bg-[#05091A] text-xs text-slate-300 overflow-x-auto">
          {JSON.stringify(analytics, null, 2)}
        </pre>
      </div>
    );
  }

  if (activeModule === "credits" || activeModule === "billing") {
    return (
      <div className="space-y-6">
        <div className="grid md:grid-cols-3 gap-4">
          <div className="saas-card p-5">
            <div className="text-xs text-slate-400">Current Plan</div>
            <div className="text-xl font-bold mt-1">{subscription?.plan?.name} ({subscription?.subscription?.status})</div>
          </div>
          <div className="saas-card p-5">
            <div className="text-xs text-slate-400">Available AI Credits</div>
            <div className="text-xl font-bold mt-1 text-purple-300">{subscription?.credits?.available_credits ?? 0}</div>
          </div>
          <div className="saas-card p-5">
            <div className="text-xs text-slate-400">Video Quota Used</div>
            <div className="text-xl font-bold mt-1">
              SF: {subscription?.subscription?.short_form_used_this_period}/{subscription?.plan?.max_short_form_videos} · LF: {subscription?.subscription?.long_form_used_this_period}/{subscription?.plan?.max_long_form_videos}
            </div>
          </div>
        </div>

        <div className="grid md:grid-cols-4 gap-4">
          {plans.map((p) => (
            <div key={p.id} className="saas-card p-5 flex flex-col justify-between space-y-3">
              <div>
                <div className="font-bold">{p.name}</div>
                <div className="text-2xl font-extrabold text-purple-300 mt-1">${(p.monthly_price_cents / 100).toFixed(0)}<span className="text-xs text-slate-400">/mo</span></div>
                <div className="text-xs text-slate-400 mt-2">{p.monthly_ai_credits} credits · {p.max_workspaces} workspaces · {p.max_niches} niches</div>
              </div>
              <button
                onClick={async () => {
                  try {
                    const res = await apiRequest("/billing/checkout", {
                      method: "POST",
                      body: JSON.stringify({
                        plan_id: p.id,
                        success_url: window.location.href,
                        cancel_url: window.location.href,
                      }),
                    });
                    window.location.href = res.checkout_url;
                  } catch (err: any) {
                    onNotify(err.message, true);
                  }
                }}
                className="py-2 rounded-lg electric-gradient text-xs font-semibold flex items-center justify-center gap-1"
              >
                <CreditCard className="w-3.5 h-3.5" /> Upgrade
              </button>
            </div>
          ))}
        </div>

        <div className="saas-card p-5 space-y-2">
          <h4 className="font-semibold text-sm">Credit Ledger &amp; Invoices ({invoices.length} invoices)</h4>
          {(subscription?.transactions || []).map((tx: any) => (
            <div key={tx.id} className="flex justify-between text-xs py-1.5 border-b border-slate-800/70">
              <span>{tx.action_name} ({tx.tx_type})</span>
              <span className={tx.credits_delta >= 0 ? "text-emerald-400" : "text-amber-300"}>{tx.credits_delta}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeModule === "settings") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={saveCredential} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><KeyRound className="w-4 h-4 text-purple-400" /> Encrypted AI Provider Credentials (BYOK)</h3>
          <select value={credProvider} onChange={(e) => setCredProvider(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
            <option value="gemini">Google Gemini</option>
            <option value="tavily">Tavily Research</option>
            <option value="serper">Serper Search</option>
            <option value="youtube">YouTube Data API v3</option>
            <option value="elevenlabs">ElevenLabs TTS</option>
            <option value="heygen">HeyGen Avatar API</option>
            <option value="did">D-ID API</option>
            <option value="runway">Runway Gen-3 API</option>
          </select>
          <input required type="password" placeholder="API Key (stored Fernet-encrypted)" value={credKey} onChange={(e) => setCredKey(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Encrypt &amp; Save Key</button>
        </form>

        <div className="saas-card p-6 space-y-4">
          <h3 className="font-semibold">Configured Vault Keys (Masked)</h3>
          {credentials.map((c) => (
            <div key={c.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between text-sm">
              <span className="uppercase font-medium">{c.provider_name}</span>
              <span className="text-slate-400 font-mono text-xs">{c.key_hint}</span>
            </div>
          ))}
          <div className="pt-4 border-t border-slate-800 space-y-2">
            <h4 className="font-semibold text-sm">Data Governance &amp; Account Lifecycle</h4>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={async () => {
                  try {
                    const data = await apiRequest("/auth/export-data", { method: "POST" });
                    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    a.href = url;
                    a.download = "tenant-export.json";
                    a.click();
                    onNotify("Tenant data exported.");
                  } catch (err: any) {
                    onNotify(err.message, true);
                  }
                }}
                className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold"
              >
                Export Tenant Data (JSON)
              </button>
              <button
                type="button"
                onClick={async () => {
                  if (!confirm("Deactivate organization and all tenant user accounts?")) return;
                  try {
                    await apiRequest("/auth/account", { method: "DELETE" });
                    onNotify("Organization account deactivated.");
                  } catch (err: any) {
                    onNotify(err.message, true);
                  }
                }}
                className="px-3 py-2 rounded-lg bg-red-600/80 hover:bg-red-600 text-xs font-semibold"
              >
                Delete Organization Account
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (activeModule === "team") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={inviteMember} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><UserPlus className="w-4 h-4 text-purple-400" /> Invite Organization Member</h3>
          <input required placeholder="Full Name" value={inviteName} onChange={(e) => setInviteName(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <input required type="email" placeholder="Email" value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <input required type="password" minLength={8} placeholder="Temporary Password" value={invitePass} onChange={(e) => setInvitePass(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            <option value="organization_admin">Organization Admin</option>
            <option value="content_manager">Content Manager</option>
            <option value="editor_reviewer">Editor / Reviewer</option>
          </select>
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Add Member</button>
        </form>
        <div className="saas-card p-6 space-y-2">
          <h3 className="font-semibold">Organization Team</h3>
          {team.map((m) => (
            <div key={m.member_id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between text-sm">
              <span>{m.full_name} ({m.email})</span>
              <span className="text-xs text-purple-300">{m.role_name}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Notifications
  return (
    <div className="saas-card p-6 space-y-3">
      <h3 className="font-semibold flex items-center gap-2"><Bell className="w-4 h-4 text-purple-400" /> Notifications</h3>
      {notifications.map((n) => (
        <div key={n.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between items-center text-sm">
          <div>
            <div className="font-medium">{n.title}</div>
            <div className="text-xs text-slate-400">{n.message}</div>
          </div>
          {!n.is_read && (
            <button onClick={() => markRead(n.id)} className="text-xs px-2.5 py-1 rounded bg-purple-600/30 text-purple-200">
              Mark Read
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
