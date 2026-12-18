"use client";

import { useState } from "react";
import { apiRequest } from "@/lib/api";
import { Play, Sparkles, TrendingUp, Users, Layers, FolderKanban, Target } from "lucide-react";

interface Props {
  activeModule: string;
  analytics: any;
  workspaces: any[];
  niches: any[];
  campaigns: any[];
  topics: any[];
  competitors: any[];
  reports: any[];
  onRefresh: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function OverviewAndPipeline({
  activeModule,
  analytics,
  workspaces,
  niches,
  campaigns,
  topics,
  competitors,
  reports,
  onRefresh,
  onNotify,
}: Props) {
  const [wsName, setWsName] = useState("");
  const [wsVoice, setWsVoice] = useState("Authoritative & Clear");
  const [nicheWs, setNicheWs] = useState(workspaces[0]?.id || "");
  const [nicheName, setNicheName] = useState("");
  const [nicheIndustry, setNicheIndustry] = useState("");
  const [nicheAudience, setNicheAudience] = useState("");
  const [nicheKeywords, setNicheKeywords] = useState("");

  const [campWs, setCampWs] = useState(workspaces[0]?.id || "");
  const [campNiche, setCampNiche] = useState(niches[0]?.id || "");
  const [campName, setCampName] = useState("");
  const [campFormat, setCampFormat] = useState<"short_form" | "long_form">("short_form");
  const [campPlatform, setCampPlatform] = useState("youtube_shorts");

  const [discoverNiche, setDiscoverNiche] = useState(niches[0]?.id || "");
  const [discoverFocus, setDiscoverFocus] = useState("");

  const [compName, setCompName] = useState("");
  const [compPlatform, setCompPlatform] = useState("youtube");
  const [compUrl, setCompUrl] = useState("");
  const [compNiche, setCompNiche] = useState(niches[0]?.id || "");

  const [workflowStatus, setWorkflowStatus] = useState<any>(null);
  const [activeCampId, setActiveCampId] = useState("");
  const [selectedTopicResume, setSelectedTopicResume] = useState("");

  async function createWorkspace(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/workspaces", {
        method: "POST",
        body: JSON.stringify({ name: wsName, brand_voice: wsVoice }),
      });
      setWsName("");
      onNotify("Workspace created.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function createNiche(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/niches", {
        method: "POST",
        body: JSON.stringify({
          workspace_id: nicheWs || workspaces[0]?.id,
          name: nicheName,
          industry: nicheIndustry,
          target_audience: nicheAudience,
          seed_keywords: nicheKeywords.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      });
      setNicheName("");
      onNotify("Content niche added.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function createCampaign(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/campaigns", {
        method: "POST",
        body: JSON.stringify({
          workspace_id: campWs || workspaces[0]?.id,
          niche_id: campNiche || niches[0]?.id,
          name: campName,
          target_format: campFormat,
          target_platforms: [campPlatform],
        }),
      });
      setCampName("");
      onNotify("Campaign created.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function startLangGraphWorkflow(campaignId: string) {
    try {
      setActiveCampId(campaignId);
      const res = await apiRequest(`/campaigns/${campaignId}/workflow/start`, {
        method: "POST",
        body: JSON.stringify({ video_provider: "ffmpeg_storyboard", run_async: false }),
      });
      setWorkflowStatus(res);
      onNotify(`LangGraph workflow status: ${res.status}`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function inspectWorkflow(campaignId: string) {
    try {
      setActiveCampId(campaignId);
      const res = await apiRequest(`/campaigns/${campaignId}/workflow/status`);
      setWorkflowStatus(res.latest_run || null);
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function resumeTopicGate() {
    if (!activeCampId || !selectedTopicResume) return;
    try {
      const res = await apiRequest(`/campaigns/${activeCampId}/workflow/resume`, {
        method: "POST",
        body: JSON.stringify({ selected_topic_id: selectedTopicResume }),
      });
      setWorkflowStatus(res);
      onNotify(`Workflow resumed: ${res.status}`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function runResearchAgent(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/research/topics/discover", {
        method: "POST",
        body: JSON.stringify({ niche_id: discoverNiche || niches[0]?.id, custom_focus: discoverFocus }),
      });
      onNotify("Agent 1 discovered new viral topics.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function addCompetitor(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/competitors", {
        method: "POST",
        body: JSON.stringify({
          workspace_id: workspaces[0]?.id,
          niche_id: compNiche || niches[0]?.id,
          name: compName,
          platform: compPlatform,
          profile_url: compUrl,
        }),
      });
      setCompName("");
      setCompUrl("");
      onNotify("Competitor added.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function analyzeCompetitor(id: string) {
    try {
      await apiRequest(`/competitors/${id}/analyze`, { method: "POST" });
      onNotify("Agent 2 generated competitor report.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  if (activeModule === "overview") {
    const kpis = [
      { label: "Total Campaigns", val: analytics?.total_campaigns ?? 0 },
      { label: "Researched Topics", val: analytics?.total_researched_topics ?? 0 },
      { label: "Competitors Analyzed", val: analytics?.competitors_analyzed ?? 0 },
      { label: "Scripts Generated", val: analytics?.scripts_generated ?? 0 },
      { label: "Videos Generated", val: analytics?.videos_generated ?? 0 },
      { label: "Short-Form Videos", val: analytics?.short_form_videos ?? 0 },
      { label: "Long-Form Videos", val: analytics?.long_form_videos ?? 0 },
      { label: "Awaiting Approval", val: analytics?.videos_awaiting_approval ?? 0 },
      { label: "Approved Videos", val: analytics?.approved_videos ?? 0 },
      { label: "Published Videos", val: analytics?.published_videos ?? 0 },
      { label: "Failed Uploads", val: analytics?.failed_uploads ?? 0 },
      { label: "Available AI Credits", val: analytics?.available_ai_credits ?? 0 },
      { label: "Monthly Credits Used", val: analytics?.monthly_usage_credits ?? 0 },
    ];
    return (
      <div className="space-y-6">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {kpis.map((k) => (
            <div key={k.label} className="saas-card p-4">
              <div className="text-xs text-slate-400">{k.label}</div>
              <div className="text-2xl font-bold mt-1">{k.val}</div>
            </div>
          ))}
        </div>

        <div className="saas-card p-6">
          <h3 className="font-semibold mb-4 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-purple-400" /> Production Pipeline Throughput
          </h3>
          <div className="space-y-3">
            {[
              { label: "Topics Researched", count: analytics?.total_researched_topics ?? 0, max: 50 },
              { label: "Scripts Written", count: analytics?.scripts_generated ?? 0, max: 50 },
              { label: "Videos Produced", count: analytics?.videos_generated ?? 0, max: 50 },
              { label: "Published Live", count: analytics?.published_videos ?? 0, max: 50 },
            ].map((bar) => (
              <div key={bar.label} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span>{bar.label}</span>
                  <span>{bar.count}</span>
                </div>
                <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                  <div
                    className="h-full electric-gradient transition-all"
                    style={{ width: `${Math.min(100, (bar.count / Math.max(1, bar.max)) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (activeModule === "workspaces") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Layers className="w-4 h-4 text-purple-400" /> My Workspaces</h3>
          {workspaces.map((w) => (
            <div key={w.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800">
              <div className="font-medium">{w.name}</div>
              <div className="text-xs text-slate-400 mt-1">Voice: {w.brand_voice} · Lang: {w.default_language}</div>
            </div>
          ))}
        </div>
        <form onSubmit={createWorkspace} className="saas-card p-6 space-y-4">
          <h3 className="font-semibold">Create Workspace</h3>
          <input
            required
            placeholder="Workspace Name"
            value={wsName}
            onChange={(e) => setWsName(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
          />
          <input
            placeholder="Brand Voice"
            value={wsVoice}
            onChange={(e) => setWsVoice(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm"
          />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">
            Create Workspace
          </button>
        </form>
      </div>
    );
  }

  if (activeModule === "niches") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Target className="w-4 h-4 text-purple-400" /> Content Niches</h3>
          {niches.map((n) => (
            <div key={n.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800">
              <div className="font-medium">{n.name} <span className="text-xs text-purple-300">({n.industry})</span></div>
              <div className="text-xs text-slate-400 mt-1">Audience: {n.target_audience || "General"}</div>
              <div className="flex flex-wrap gap-1 mt-2">
                {(n.seed_keywords || []).map((k: string) => (
                  <span key={k} className="text-[11px] px-2 py-0.5 rounded bg-purple-500/15 text-purple-300">{k}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
        <form onSubmit={createNiche} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold">Add Content Niche</h3>
          <select value={nicheWs} onChange={(e) => setNicheWs(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
          </select>
          <input required placeholder="Niche Name (e.g. AI Productivity)" value={nicheName} onChange={(e) => setNicheName(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <input required placeholder="Industry" value={nicheIndustry} onChange={(e) => setNicheIndustry(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <input placeholder="Target Audience" value={nicheAudience} onChange={(e) => setNicheAudience(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <input placeholder="Seed keywords (comma separated)" value={nicheKeywords} onChange={(e) => setNicheKeywords(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Add Niche</button>
        </form>
      </div>
    );
  }

  if (activeModule === "campaigns") {
    return (
      <div className="space-y-6">
        <div className="grid lg:grid-cols-2 gap-6">
          <div className="saas-card p-6 space-y-3">
            <h3 className="font-semibold flex items-center gap-2"><FolderKanban className="w-4 h-4 text-purple-400" /> Campaigns &amp; LangGraph Pipeline</h3>
            {campaigns.map((c) => (
              <div key={c.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between items-center gap-3">
                <div>
                  <div className="font-medium">{c.name}</div>
                  <div className="text-xs text-slate-400">
                    {c.target_format} · {(c.target_platforms || []).join(", ")} · Status: <span className="text-purple-300">{c.status}</span>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => startLangGraphWorkflow(c.id)} className="text-xs px-3 py-1.5 rounded-lg electric-gradient flex items-center gap-1">
                    <Play className="w-3 h-3" /> Run Workflow
                  </button>
                  <button onClick={() => inspectWorkflow(c.id)} className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-800">
                    State
                  </button>
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={createCampaign} className="saas-card p-6 space-y-3">
            <h3 className="font-semibold">New Campaign</h3>
            <select value={campWs} onChange={(e) => setCampWs(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
            <select value={campNiche} onChange={(e) => setCampNiche(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              {niches.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
            </select>
            <input required placeholder="Campaign Name" value={campName} onChange={(e) => setCampName(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
            <div className="grid grid-cols-2 gap-3">
              <select value={campFormat} onChange={(e) => setCampFormat(e.target.value as any)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
                <option value="short_form">Short-Form (9:16)</option>
                <option value="long_form">Long-Form (16:9)</option>
              </select>
              <select value={campPlatform} onChange={(e) => setCampPlatform(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
                <option value="youtube_shorts">YouTube Shorts</option>
                <option value="instagram_reels">Instagram Reels</option>
                <option value="tiktok">TikTok</option>
                <option value="youtube">YouTube Long-Form</option>
              </select>
            </div>
            <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Create Campaign</button>
          </form>
        </div>

        {workflowStatus && (
          <div className="saas-card p-5 space-y-3">
            <div className="flex justify-between items-center">
              <div className="font-semibold text-sm">LangGraph Checkpoint Monitor — Node: {workflowStatus.current_node}</div>
              <span className="text-xs px-2 py-0.5 rounded bg-purple-500/20 text-purple-300">{workflowStatus.status}</span>
            </div>
            {workflowStatus.last_error && (
              <div className="text-xs text-red-300 bg-red-500/10 p-3 rounded-lg">{workflowStatus.last_error}</div>
            )}
            {workflowStatus.status === "interrupted_topic" && (
              <div className="flex gap-2 items-center pt-2">
                <select value={selectedTopicResume} onChange={(e) => setSelectedTopicResume(e.target.value)} className="flex-1 px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-xs">
                  <option value="">Select researched topic to resume HITL gate...</option>
                  {topics.map((t) => <option key={t.id} value={t.id}>{t.title} (Score: {t.opportunity_score})</option>)}
                </select>
                <button onClick={resumeTopicGate} className="px-3 py-2 rounded-lg electric-gradient text-xs font-semibold">
                  Resume Pipeline
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    );
  }

  if (activeModule === "research") {
    return (
      <div className="space-y-6">
        <form onSubmit={runResearchAgent} className="saas-card p-5 flex flex-wrap gap-3 items-center">
          <select value={discoverNiche} onChange={(e) => setDiscoverNiche(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            {niches.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
          </select>
          <input placeholder="Optional focus keyword" value={discoverFocus} onChange={(e) => setDiscoverFocus(e.target.value)} className="flex-1 min-w-[200px] px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold flex items-center gap-2">
            <Sparkles className="w-4 h-4" /> Run Viral Topic Researcher
          </button>
        </form>

        <div className="grid md:grid-cols-2 gap-4">
          {topics.map((t) => (
            <div key={t.id} className="saas-card p-5 space-y-2">
              <div className="flex justify-between items-start gap-2">
                <h4 className="font-semibold">{t.title}</h4>
                <span className="text-xs px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300">Score {t.opportunity_score}</span>
              </div>
              <p className="text-xs text-slate-300">{t.description}</p>
              <div className="text-xs text-slate-400">Format: {t.suggested_format} · Sources: {(t.sources || []).length}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Competitor Analysis
  return (
    <div className="space-y-6">
      <form onSubmit={addCompetitor} className="saas-card p-5 grid md:grid-cols-5 gap-3">
        <select value={compNiche} onChange={(e) => setCompNiche(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
          {niches.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
        </select>
        <input required placeholder="Competitor Name" value={compName} onChange={(e) => setCompName(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
        <select value={compPlatform} onChange={(e) => setCompPlatform(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
          <option value="youtube">YouTube</option>
          <option value="instagram">Instagram</option>
          <option value="tiktok">TikTok</option>
          <option value="linkedin">LinkedIn</option>
          <option value="web">Website</option>
        </select>
        <input required placeholder="Public Profile URL" value={compUrl} onChange={(e) => setCompUrl(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
        <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Add Competitor</button>
      </form>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-5 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Users className="w-4 h-4 text-purple-400" /> Tracked Competitors</h3>
          {competitors.map((c) => (
            <div key={c.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between items-center">
              <div>
                <div className="font-medium text-sm">{c.name} ({c.platform})</div>
                <div className="text-xs text-slate-400 truncate max-w-xs">{c.profile_url}</div>
              </div>
              <button onClick={() => analyzeCompetitor(c.id)} className="text-xs px-3 py-1.5 rounded-lg electric-gradient">
                Analyze
              </button>
            </div>
          ))}
        </div>

        <div className="saas-card p-5 space-y-3">
          <h3 className="font-semibold">Competitor Gap Reports</h3>
          {reports.map((r) => (
            <div key={r.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 space-y-1 text-xs">
              <div className="font-semibold text-purple-300">Source: {r.data_source}</div>
              <p className="text-slate-300">{r.summary}</p>
              <div className="text-slate-400">Gaps: {(r.content_gaps || []).join(" · ")}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
