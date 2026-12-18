"use client";

import { useState } from "react";
import {
  BookOpen,
  Sparkles,
  CheckCircle2,
  KeyRound,
  Shield,
  Video,
  HelpCircle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Cpu,
} from "lucide-react";

interface Props {
  onNavigate: (moduleId: string) => void;
}

const QUICK_START = [
  {
    step: 1,
    title: "Configure Workspace & Content Niches",
    desc: "Define your brand voice, watermark text, target audience, and seed keywords for each niche.",
    module: "niches",
    cta: "Open Niches",
  },
  {
    step: 2,
    title: "Discover Viral Topics (Agent 1)",
    desc: "Run the Viral Topic Researcher to gather live Tavily/Serper/YouTube/Reddit signals with opportunity scores.",
    module: "research",
    cta: "Run Research",
  },
  {
    step: 3,
    title: "Analyze Competitors (Agent 2)",
    desc: "Add public competitor URLs to extract themes, hooks, formats, and content gaps without bypassing auth.",
    module: "competitors",
    cta: "Analyze Competitors",
  },
  {
    step: 4,
    title: "Generate & Edit Video (Agents 3 & 4)",
    desc: "Create short-form (9:16) or long-form (16:9) scripts, voiceovers, and FFmpeg-edited exports with SRT subtitles.",
    module: "generator",
    cta: "Open Video Studio",
  },
  {
    step: 5,
    title: "Approve Content (Agent 5A Gate)",
    desc: "Preview the edited MP4 and approve, reject, or request edits. Nothing can be published without explicit approval.",
    module: "approvals",
    cta: "Approval Center",
  },
  {
    step: 6,
    title: "Publish or Schedule (Agent 5B)",
    desc: "Publish via connected OAuth social accounts or export the Supported Manual Publishing Package.",
    module: "calendar",
    cta: "Publishing Calendar",
  },
];

const FAQS = [
  {
    q: "How does the LangGraph Multi-Agent Workflow handle human approval?",
    a: "When you click 'Run Workflow' on a campaign, LangGraph checkpoints state in the database and pauses at two Human-in-the-Loop (HITL) gates: (1) Topic Selection after research, and (2) Human Approval after FFmpeg editing. You can resume directly from Campaigns or Approval Center.",
  },
  {
    q: "Why do HeyGen, Runway, or ElevenLabs ask for an API key?",
    a: "OmniStudio AI never fabricates or mocks paid external services. Add your own keys encrypted in Settings -> AI Provider Credentials (BYOK), or configure them globally in the server environment. For local video rendering without paid avatar keys, select the built-in FFmpeg Storyboard Engine.",
  },
  {
    q: "What happens if an agent fails mid-workflow?",
    a: "AI credits are reserved before execution and automatically released back to your balance if a provider call fails. Publishing uses deterministic idempotency keys so retries never create duplicate social posts.",
  },
  {
    q: "What if my social media account is not eligible for direct API publishing?",
    a: "YouTube, Instagram, Facebook, TikTok, and LinkedIn APIs require official OAuth credentials and platform app review. Whenever direct publishing isn't available, select 'Manual Publishing Package' in Publishing Calendar to download the final MP4, SRT subtitles, and formatted captions.",
  },
];

export function HelpGuide({ onNavigate }: Props) {
  const [faqFilter, setFaqFilter] = useState("");
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const visibleFaqs = FAQS.filter(
    (f) =>
      f.q.toLowerCase().includes(faqFilter.toLowerCase()) ||
      f.a.toLowerCase().includes(faqFilter.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="saas-glow-card p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-2xl electric-gradient flex items-center justify-center shrink-0">
            <BookOpen className="w-6 h-6 text-white" />
          </div>
          <div>
            <h2 className="text-xl font-bold">OmniStudio AI — Interactive Help &amp; Operations Guide</h2>
            <p className="text-xs text-slate-300 mt-1 max-w-2xl">
              Step-by-step playbook for running your 5-agent content agency pipeline, configuring encrypted AI keys,
              managing RBAC roles, and publishing safely across social channels.
            </p>
          </div>
        </div>
        <button
          onClick={() => onNavigate("campaigns")}
          className="px-4 py-2.5 rounded-xl electric-gradient text-xs font-semibold flex items-center gap-2 shrink-0"
        >
          <Sparkles className="w-4 h-4" /> Launch a Campaign
        </button>
      </div>

      {/* 6-Step Quick-Start Playbook */}
      <div className="saas-card p-6 space-y-4">
        <h3 className="font-semibold text-base flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Quick-Start Workflow (Idea to Published Video)
        </h3>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {QUICK_START.map((item) => (
            <div
              key={item.step}
              className="p-4 rounded-xl bg-[#091029] border border-indigo-500/20 flex flex-col justify-between space-y-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full electric-gradient text-white text-xs font-bold flex items-center justify-center">
                    {item.step}
                  </span>
                  <h4 className="font-semibold text-sm">{item.title}</h4>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{item.desc}</p>
              </div>
              <button
                onClick={() => onNavigate(item.module)}
                className="text-xs text-purple-300 hover:text-white font-medium flex items-center gap-1 self-start"
              >
                {item.cta} <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* 5 Agents & Security / Billing Reference */}
      <div className="grid lg:grid-cols-3 gap-5">
        <div className="saas-card p-5 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Cpu className="w-4 h-4 text-purple-400" /> 5 Specialized AI Agents
          </h3>
          <ul className="space-y-2 text-xs text-slate-300">
            <li><strong className="text-white">1. Viral Topic Researcher:</strong> Live trend signals + cited sources + opportunity score.</li>
            <li><strong className="text-white">2. Competitor Analyst:</strong> Public metadata &amp; YouTube API analysis for content gaps.</li>
            <li><strong className="text-white">3. AI Video Generator:</strong> Hooked/chaptered scripts, TTS audio, avatars, 9:16 &amp; 16:9 renders.</li>
            <li><strong className="text-white">4. Automated Video Editor:</strong> FFmpeg silence cut, loudnorm, subtitles, thumbnails &amp; watermarks.</li>
            <li><strong className="text-white">5. Approval &amp; Publisher:</strong> Mandatory human sign-off + idempotent OAuth/manual publishing.</li>
          </ul>
        </div>

        <div className="saas-card p-5 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-amber-400" /> Provider Keys &amp; Capability Rules
          </h3>
          <p className="text-xs text-slate-300 leading-relaxed">
            Store tenant-specific API keys in <strong className="text-white">Settings → Encrypted AI Credentials</strong>.
            Keys are encrypted at rest with per-tenant Fernet keys and never returned in plaintext.
          </p>
          <ul className="space-y-1.5 text-xs text-slate-400">
            <li>• <strong>FFmpeg Storyboard:</strong> Built-in, supports 9:16 &amp; 16:9 up to 1800s.</li>
            <li>• <strong>Runway Gen-3:</strong> Short-form clips up to 10s (validated pre-run).</li>
            <li>• <strong>HeyGen / D-ID:</strong> Talking avatars up to 300s / 180s.</li>
          </ul>
          <button
            onClick={() => onNavigate("settings")}
            className="text-xs text-purple-300 hover:text-white flex items-center gap-1"
          >
            Configure AI Keys <ArrowRight className="w-3 h-3" />
          </button>
        </div>

        <div className="saas-card p-5 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Shield className="w-4 h-4 text-sky-400" /> Team RBAC &amp; Plan Quotas
          </h3>
          <ul className="space-y-1.5 text-xs text-slate-300">
            <li><strong className="text-white">Organization Owner:</strong> Full billing, BYOK keys, export, deletion, team &amp; publishing.</li>
            <li><strong className="text-white">Organization Admin:</strong> Workspaces, team invites, social OAuth &amp; campaigns.</li>
            <li><strong className="text-white">Content Manager:</strong> Niches, campaigns, AI agents &amp; scheduling approved posts.</li>
            <li><strong className="text-white">Editor / Reviewer:</strong> Video editing, previews, and Approve/Reject decisions.</li>
          </ul>
          <button
            onClick={() => onNavigate("team")}
            className="text-xs text-purple-300 hover:text-white flex items-center gap-1"
          >
            Manage Team Roles <ArrowRight className="w-3 h-3" />
          </button>
        </div>
      </div>

      {/* Searchable FAQ */}
      <div className="saas-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-semibold text-base flex items-center gap-2">
            <HelpCircle className="w-4 h-4 text-purple-400" /> Frequently Asked Questions
          </h3>
          <input
            value={faqFilter}
            onChange={(e) => setFaqFilter(e.target.value)}
            placeholder="Filter help topics..."
            className="px-3.5 py-1.5 rounded-lg bg-[#05091A] border border-slate-700 text-xs w-64 focus:outline-none focus:border-purple-500"
          />
        </div>

        <div className="space-y-2.5">
          {visibleFaqs.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="rounded-xl bg-[#091029] border border-slate-800 overflow-hidden">
                <button
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full px-4 py-3 text-left flex items-center justify-between text-sm font-medium hover:bg-indigo-950/40"
                >
                  <span>{item.q}</span>
                  {isOpen ? <ChevronUp className="w-4 h-4 text-purple-300" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
                </button>
                {isOpen && (
                  <div className="px-4 pb-3.5 text-xs text-slate-300 leading-relaxed border-t border-slate-800/70 pt-2.5">
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Video Pipeline Quick Reference Footer */}
      <div className="saas-card px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-300">
        <span className="flex items-center gap-2">
          <Video className="w-4 h-4 text-purple-400" />
          Need interactive API schemas? Open the live Swagger docs at <code className="text-purple-300">/docs</code> on port 8000.
        </span>
        <button
          onClick={() => onNavigate("overview")}
          className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-white font-medium"
        >
          Return to Dashboard
        </button>
      </div>
    </div>
  );
}
