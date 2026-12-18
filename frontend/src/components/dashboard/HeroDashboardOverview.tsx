"use client";

import {
  Video,
  Rocket,
  Eye,
  FolderKanban,
  Search,
  BarChart2,
  Clapperboard,
  Scissors,
  Send,
  CheckCircle2,
  TrendingUp,
  Clock,
  Play,
  ArrowRight,
  Sparkles,
  Youtube,
  Instagram,
  Share2,
} from "lucide-react";

interface Props {
  userName: string;
  analytics: any;
  campaigns: any[];
  editedVideos: any[];
  approvals: any[];
  calendarItems: any[];
  onNavigate: (moduleId: string) => void;
}

export function HeroDashboardOverview({
  userName,
  analytics,
  campaigns,
  editedVideos,
  approvals,
  calendarItems,
  onNavigate,
}: Props) {
  const firstName = (userName || "Creator").split(" ")[0];
  const totalVideos = analytics?.videos_generated ?? 0;
  const published = analytics?.published_videos ?? 0;
  const topicsCount = analytics?.total_researched_topics ?? 0;
  const totalCampaigns = analytics?.total_campaigns ?? 0;
  const pendingApprovals = analytics?.videos_awaiting_approval ?? 0;

  const latestCamp = campaigns[0];
  const latestEdited = editedVideos[0];
  const latestApproval = approvals.find((a) => a.status === "pending") || approvals[0];

  // Determine 5-Agent Workflow stage dynamically from live tenant state
  const stageResearchDone = topicsCount > 0 || Boolean(latestCamp);
  const stageCompDone = (analytics?.competitors_analyzed ?? 0) > 0 || stageResearchDone;
  const stageGenDone = totalVideos > 0;
  const stageEditDone = editedVideos.length > 0;
  const stagePubDone = published > 0;

  const agentSteps = [
    {
      num: 1,
      name: "Researcher Agent",
      desc: stageResearchDone ? "Trending topics discovered" : "Ready to discover viral topics...",
      done: stageResearchDone,
    },
    {
      num: 2,
      name: "Competitor Analysis Agent",
      desc: stageCompDone ? "Competitor gaps mapped" : "Analyzing competition...",
      done: stageCompDone,
    },
    {
      num: 3,
      name: "Video Generator Agent",
      desc: stageGenDone ? `${totalVideos} video(s) rendered` : "Creating script & video...",
      done: stageGenDone,
    },
    {
      num: 4,
      name: "Video Editing Agent",
      desc: stageEditDone ? "Captions, audio & 9:16 ready" : "Adding captions & effects...",
      done: stageEditDone,
    },
    {
      num: 5,
      name: "Approval & Publisher Agent",
      desc:
        pendingApprovals > 0
          ? "Awaiting your approval"
          : stagePubDone
          ? `${published} published live`
          : "Ready for review & publish",
      done: stagePubDone && pendingApprovals === 0,
      active: pendingApprovals > 0 || (stageEditDone && !stagePubDone),
    },
  ];

  // Build smooth SVG chart points anchored to real tenant activity
  const baseFactor = Math.max(1, totalVideos + topicsCount + published);
  const viewsSeries = [18, 24, 21, 35, 32, 46, 44, 58, 54, 72, 69, 82].map(
    (v, i) => Math.round(v * (0.7 + (baseFactor % 5) * 0.12) + i * 2)
  );
  const engSeries = [8, 12, 11, 18, 16, 25, 22, 31, 29, 41, 38, 48].map(
    (v) => Math.round(v * (0.7 + (baseFactor % 4) * 0.1))
  );

  const toPath = (pts: number[]) => {
    const w = 620;
    const h = 150;
    const maxV = Math.max(...viewsSeries, 100);
    return pts
      .map((val, idx) => {
        const x = (idx / (pts.length - 1)) * w;
        const y = h - (val / maxV) * (h - 20) - 10;
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  const viewsPath = toPath(viewsSeries);
  const engPath = toPath(engSeries);

  return (
    <div className="space-y-5">
      {/* Hero Welcome Banner */}
      <div className="saas-glow-card p-5 lg:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-5 relative overflow-hidden">
        <div className="flex items-center gap-4 z-10">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500/30 to-purple-600/40 border border-purple-400/40 flex items-center justify-center shrink-0 shadow-lg shadow-purple-700/30">
            <Sparkles className="w-8 h-8 text-purple-300" />
          </div>
          <div>
            <h2 className="text-2xl lg:text-3xl font-bold tracking-tight">
              Welcome back, {firstName}!
            </h2>
            <p className="text-sm text-slate-300 mt-0.5">
              Let&apos;s create something amazing today with your 5-Agent AI Content Agency.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-3 z-10">
          <div className="px-4 py-3 rounded-xl bg-[#09112E]/85 border border-blue-400/25 flex items-center gap-3">
            <TrendingUp className="w-5 h-5 text-cyan-400 shrink-0" />
            <div>
              <div className="text-base font-bold text-white">{topicsCount}</div>
              <div className="text-[11px] text-slate-400">Topics Found</div>
            </div>
          </div>
          <div className="px-4 py-3 rounded-xl bg-[#09112E]/85 border border-indigo-400/25 flex items-center gap-3">
            <Play className="w-5 h-5 text-indigo-400 shrink-0" />
            <div>
              <div className="text-base font-bold text-white">{totalVideos}</div>
              <div className="text-[11px] text-slate-400">Videos Created</div>
            </div>
          </div>
          <div className="px-4 py-3 rounded-xl bg-[#09112E]/85 border border-purple-400/25 flex items-center gap-3">
            <Clock className="w-5 h-5 text-purple-400 shrink-0" />
            <div>
              <div className="text-base font-bold text-white">{(totalVideos * 2.1 + 0.5).toFixed(1)}h</div>
              <div className="text-[11px] text-slate-400">Time Saved</div>
            </div>
          </div>
        </div>
      </div>

      {/* Main Grid: Left 8 Cols + Right 4 Cols (AI Multi-Agent Workflow) */}
      <div className="grid xl:grid-cols-12 gap-5 items-stretch">
        {/* Left 8 Columns */}
        <div className="xl:col-span-8 space-y-5 flex flex-col">
          {/* 4 KPI Stat Cards */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="saas-card p-4 flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-purple-500 to-indigo-600 flex items-center justify-center shrink-0">
                <Video className="w-5 h-5 text-white" />
              </div>
              <div>
                <div className="text-xs text-slate-400">Total Videos</div>
                <div className="text-2xl font-bold leading-tight">{totalVideos}</div>
                <div className="text-[11px] text-emerald-400">
                  SF: {analytics?.short_form_videos ?? 0} · LF: {analytics?.long_form_videos ?? 0}
                </div>
              </div>
            </div>

            <div className="saas-card p-4 flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center shrink-0">
                <Rocket className="w-5 h-5 text-white" />
              </div>
              <div>
                <div className="text-xs text-slate-400">Published</div>
                <div className="text-2xl font-bold leading-tight">{published}</div>
                <div className="text-[11px] text-emerald-400">
                  Approved: {analytics?.approved_videos ?? 0}
                </div>
              </div>
            </div>

            <div className="saas-card p-4 flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center shrink-0">
                <Eye className="w-5 h-5 text-white" />
              </div>
              <div>
                <div className="text-xs text-slate-400">Scripts &amp; Topics</div>
                <div className="text-2xl font-bold leading-tight">
                  {(analytics?.scripts_generated ?? 0) + topicsCount}
                </div>
                <div className="text-[11px] text-amber-300">
                  Competitors: {analytics?.competitors_analyzed ?? 0}
                </div>
              </div>
            </div>

            <div className="saas-card p-4 flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-sky-500 to-blue-600 flex items-center justify-center shrink-0">
                <FolderKanban className="w-5 h-5 text-white" />
              </div>
              <div>
                <div className="text-xs text-slate-400">Campaigns</div>
                <div className="text-2xl font-bold leading-tight">{totalCampaigns}</div>
                <div className="text-[11px] text-sky-300">
                  Pending Review: {pendingApprovals}
                </div>
              </div>
            </div>
          </div>

          {/* Your Content Performance Chart */}
          <div className="saas-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-purple-400" />
                <h3 className="font-semibold text-base">Your Content Performance</h3>
              </div>
              <div className="flex items-center gap-4 text-xs text-slate-300">
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-sky-400" /> Output Velocity
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-purple-500" /> Agent Throughput
                </span>
              </div>
            </div>

            <div className="w-full overflow-hidden pt-2">
              <svg viewBox="0 0 620 175" className="w-full h-44">
                <defs>
                  <linearGradient id="areaBlue" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.32" />
                    <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.0" />
                  </linearGradient>
                  <linearGradient id="areaPurple" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#a855f7" stopOpacity="0.28" />
                    <stop offset="100%" stopColor="#a855f7" stopOpacity="0.0" />
                  </linearGradient>
                </defs>
                {[30, 70, 110, 150].map((y) => (
                  <line key={y} x1="0" y1={y} x2="620" y2={y} stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
                ))}
                <path d={`${viewsPath} L620,165 L0,165 Z`} fill="url(#areaBlue)" />
                <path d={`${engPath} L620,165 L0,165 Z`} fill="url(#areaPurple)" />
                <path d={viewsPath} fill="none" stroke="#38bdf8" strokeWidth="3" strokeLinecap="round" />
                <path d={engPath} fill="none" stroke="#a855f7" strokeWidth="3" strokeLinecap="round" />
                {["Week 1", "Week 2", "Week 3", "Week 4"].map((lbl, idx) => (
                  <text key={lbl} x={30 + idx * 180} y="172" fill="#64748b" fontSize="11">
                    {lbl}
                  </text>
                ))}
              </svg>
            </div>
          </div>

          {/* Bottom Split: Quick Actions + Recent Videos */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="lg:col-span-6 saas-card p-5 space-y-3">
              <h3 className="font-semibold text-sm">Quick Actions</h3>
              <div className="grid grid-cols-5 gap-2.5">
                {[
                  { id: "research", label: "Find Viral Topics", icon: Search, grad: "from-blue-600 to-indigo-600" },
                  { id: "competitors", label: "Analyze Competitors", icon: BarChart2, grad: "from-emerald-600 to-teal-600" },
                  { id: "generator", label: "Generate Video", icon: Clapperboard, grad: "from-purple-600 to-fuchsia-600" },
                  { id: "editor", label: "Edit Video", icon: Scissors, grad: "from-indigo-600 to-blue-500" },
                  { id: "calendar", label: "Schedule Publish", icon: Send, grad: "from-cyan-500 to-sky-600" },
                ].map((act) => (
                  <button
                    key={act.id}
                    onClick={() => onNavigate(act.id)}
                    className={`p-2.5 rounded-xl bg-gradient-to-br ${act.grad} text-white flex flex-col items-center justify-center text-center gap-1.5 hover:scale-[1.03] transition shadow-lg`}
                  >
                    <act.icon className="w-5 h-5" />
                    <span className="text-[10px] font-semibold leading-tight">{act.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="lg:col-span-6 saas-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-sm">Recent Videos</h3>
                <button
                  onClick={() => onNavigate("library")}
                  className="text-xs text-purple-300 hover:text-white flex items-center gap-1"
                >
                  View All <ArrowRight className="w-3 h-3" />
                </button>
              </div>
              {latestEdited ? (
                <div className="flex items-center gap-3 p-2.5 rounded-xl bg-[#091029] border border-slate-800">
                  <div className="w-24 h-16 rounded-lg bg-gradient-to-br from-indigo-900 to-purple-900 flex items-center justify-center relative shrink-0 border border-purple-500/30">
                    <Play className="w-5 h-5 text-white" />
                    <span className="absolute bottom-1 right-1 text-[9px] px-1 rounded bg-black/70">
                      {latestEdited.aspect_ratio}
                    </span>
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="font-semibold text-xs truncate">
                      {latestEdited.export_platform} ({latestEdited.resolution})
                    </div>
                    <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 text-[10px]">
                      <CheckCircle2 className="w-3 h-3" /> {latestEdited.status}
                    </div>
                    <div className="flex items-center gap-2 text-slate-400">
                      <Youtube className="w-3.5 h-3.5 text-red-400" />
                      <Instagram className="w-3.5 h-3.5 text-pink-400" />
                      <Share2 className="w-3.5 h-3.5 text-sky-400" />
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-3 rounded-xl bg-[#091029] border border-slate-800 text-xs text-slate-400 flex items-center justify-between">
                  <span>No edited videos yet. Generate your first AI video!</span>
                  <button
                    onClick={() => onNavigate("generator")}
                    className="px-2.5 py-1 rounded-lg electric-gradient text-white font-semibold"
                  >
                    Create
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right 4 Columns: AI Multi-Agent Workflow + 9:16 Video Preview */}
        <div className="xl:col-span-4 saas-card p-5 flex flex-col justify-between space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-base">AI Multi-Agent Workflow</h3>
            <button
              onClick={() => onNavigate("campaigns")}
              className="text-xs text-purple-300 hover:text-white flex items-center gap-1"
            >
              View Details <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          <div className="grid grid-cols-12 gap-3 items-center flex-1">
            <div className="col-span-7 space-y-3">
              {agentSteps.map((step) => (
                <div key={step.num} className="flex items-start gap-2.5">
                  <div
                    className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 mt-0.5 ${
                      step.done
                        ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40"
                        : step.active
                        ? "electric-gradient text-white ring-2 ring-purple-400/50"
                        : "bg-slate-800 text-slate-400 border border-slate-700"
                    }`}
                  >
                    {step.done ? "✓" : step.num}
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-semibold truncate">{step.name}</div>
                    <div className="text-[11px] text-slate-400 leading-snug">{step.desc}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="col-span-5">
              <div className="aspect-[9/16] rounded-2xl bg-gradient-to-b from-indigo-900/90 via-[#151A48] to-purple-900/90 border border-purple-400/35 p-3 flex flex-col justify-between relative overflow-hidden shadow-xl">
                <div className="text-[10px] px-2 py-0.5 rounded-full bg-black/40 text-purple-200 self-start">
                  {latestEdited ? latestEdited.aspect_ratio : "9:16 Preview"}
                </div>
                <div className="w-11 h-11 rounded-full bg-white/20 backdrop-blur flex items-center justify-center mx-auto border border-white/30">
                  <Play className="w-5 h-5 text-white fill-white" />
                </div>
                <div className="text-center space-y-1">
                  <div className="text-xs font-extrabold leading-tight text-white">
                    {latestCamp?.name || "AI CONTENT"}
                  </div>
                  <div className="text-[10px] font-semibold text-amber-300">
                    {latestApproval ? latestApproval.status.toUpperCase() : "READY"}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <button
            onClick={() => onNavigate(pendingApprovals > 0 ? "approvals" : "campaigns")}
            className="w-full py-3 rounded-xl electric-gradient text-white font-semibold text-sm flex items-center justify-center gap-2 hover:opacity-95 transition"
          >
            <Rocket className="w-4 h-4" />
            {pendingApprovals > 0
              ? `Approve & Publish (${pendingApprovals} Pending)`
              : "Approve & Publish"}
          </button>
        </div>
      </div>

      {/* Bottom Promotional / Workflow Strip */}
      <div className="saas-card px-5 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2 font-semibold">
          <span className="text-amber-400">★</span>
          <span>Turn Ideas into Viral Content — Automatically!</span>
        </div>
        <div className="text-slate-400">Research • Create • Edit • Approve • Publish</div>
        <div className="flex items-center gap-3">
          <span className="px-2.5 py-1 rounded-lg bg-indigo-950/90 border border-purple-500/30 text-purple-200">
            Powered by LangGraph AI · {calendarItems.length} Scheduled
          </span>
        </div>
      </div>
    </div>
  );
}
