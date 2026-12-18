"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Home,
  LayoutGrid,
  Target,
  FolderKanban,
  Rocket,
  BarChart2,
  Wand2,
  UserCheck,
  Clapperboard,
  Scissors,
  CheckSquare,
  Calendar,
  Library,
  TrendingUp,
  Share2,
  CreditCard,
  Coins,
  Users,
  Settings,
  Bell,
  Search,
  Sun,
  Moon,
  LogOut,
  Sparkles,
  Crown,
  Zap,
  HelpCircle,
} from "lucide-react";
import { apiRequest, clearAuthTokens, getStoredUser } from "@/lib/api";
import { HeroDashboardOverview } from "@/components/dashboard/HeroDashboardOverview";
import { OverviewAndPipeline } from "@/components/dashboard/OverviewAndPipeline";
import { StudioAndApprovals } from "@/components/dashboard/StudioAndApprovals";
import { PublishingAndBilling } from "@/components/dashboard/PublishingAndBilling";
import { HelpGuide } from "@/components/dashboard/HelpGuide";

const MODULES = [
  { id: "overview", label: "Dashboard", icon: Home, group: "core" },
  { id: "workspaces", label: "My Workspaces", icon: LayoutGrid, group: "core" },
  { id: "niches", label: "Content Niches", icon: Target, group: "core" },
  { id: "campaigns", label: "Campaigns", icon: FolderKanban, group: "core" },
  { id: "research", label: "Viral Topic Research", icon: Rocket, group: "agents" },
  { id: "competitors", label: "Competitor Analysis", icon: BarChart2, group: "agents" },
  { id: "scripts", label: "AI Script Generator", icon: Wand2, group: "agents" },
  { id: "avatars", label: "Avatar Studio", icon: UserCheck, group: "agents" },
  { id: "generator", label: "Video Generator", icon: Clapperboard, group: "agents" },
  { id: "editor", label: "Video Editor", icon: Scissors, group: "agents" },
  { id: "approvals", label: "Approval Center", icon: CheckSquare, group: "publish" },
  { id: "calendar", label: "Publishing Calendar", icon: Calendar, group: "publish" },
  { id: "library", label: "Content Library", icon: Library, group: "publish" },
  { id: "analytics", label: "Analytics & Reports", icon: TrendingUp, group: "publish" },
  { id: "social", label: "Social Accounts", icon: Share2, group: "publish" },
  { id: "billing", label: "Subscription & Billing", icon: CreditCard, group: "org" },
  { id: "credits", label: "AI Usage & Credits", icon: Coins, group: "org" },
  { id: "team", label: "Team Management", icon: Users, group: "org" },
  { id: "notifications", label: "Notifications", icon: Bell, group: "org" },
  { id: "settings", label: "Settings", icon: Settings, group: "org" },
  { id: "help", label: "Help Guide", icon: HelpCircle, group: "org" },
];

export default function ClientDashboardPage() {
  const router = useRouter();
  const [activeModule, setActiveModule] = useState("overview");
  const [searchQuery, setSearchQuery] = useState("");
  const [lightMode, setLightMode] = useState(false);
  const [toast, setToast] = useState<{ msg: string; err?: boolean } | null>(null);

  const [analytics, setAnalytics] = useState<any>(null);
  const [workspaces, setWorkspaces] = useState<any[]>([]);
  const [niches, setNiches] = useState<any[]>([]);
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [topics, setTopics] = useState<any[]>([]);
  const [competitors, setCompetitors] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [scripts, setScripts] = useState<any[]>([]);
  const [avatars, setAvatars] = useState<any[]>([]);
  const [videos, setVideos] = useState<any[]>([]);
  const [editedVideos, setEditedVideos] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [socialAccounts, setSocialAccounts] = useState<any[]>([]);
  const [calendarItems, setCalendarItems] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [subscription, setSubscription] = useState<any>(null);
  const [invoices, setInvoices] = useState<any[]>([]);
  const [credentials, setCredentials] = useState<any[]>([]);
  const [team, setTeam] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);

  const notify = useCallback((msg: string, isError = false) => {
    setToast({ msg, err: isError });
    setTimeout(() => setToast(null), 5000);
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const results = await Promise.allSettled([
        apiRequest("/analytics/overview"),
        apiRequest("/workspaces"),
        apiRequest("/niches"),
        apiRequest("/campaigns"),
        apiRequest("/research/topics"),
        apiRequest("/competitors"),
        apiRequest("/competitors/reports"),
        apiRequest("/scripts"),
        apiRequest("/avatars"),
        apiRequest("/videos"),
        apiRequest("/videos/edited"),
        apiRequest("/approvals"),
        apiRequest("/social/accounts"),
        apiRequest("/publishing/calendar"),
        apiRequest("/billing/plans"),
        apiRequest("/billing/subscription"),
        apiRequest("/billing/invoices"),
        apiRequest("/settings/ai-credentials"),
        apiRequest("/team/members"),
        apiRequest("/notifications"),
      ]);
      const get = (i: number, fallback: any) =>
        results[i].status === "fulfilled" ? (results[i] as PromiseFulfilledResult<any>).value : fallback;

      setAnalytics(get(0, null));
      setWorkspaces(get(1, []));
      setNiches(get(2, []));
      setCampaigns(get(3, []));
      setTopics(get(4, []));
      setCompetitors(get(5, []));
      setReports(get(6, []));
      setScripts(get(7, []));
      setAvatars(get(8, []));
      setVideos(get(9, []));
      setEditedVideos(get(10, []));
      setApprovals(get(11, []));
      setSocialAccounts(get(12, []));
      setCalendarItems(get(13, []));
      setPlans(get(14, []));
      setSubscription(get(15, null));
      setInvoices(get(16, []));
      setCredentials(get(17, []));
      setTeam(get(18, []));
      setNotifications(get(19, []));
    } catch {
      // handled per promise
    }
  }, []);

  useEffect(() => {
    const user = getStoredUser();
    if (!user) {
      router.push("/");
      return;
    }
    loadAll();
  }, [router, loadAll]);

  function toggleTheme() {
    const next = !lightMode;
    setLightMode(next);
    document.documentElement.classList.toggle("light", next);
  }

  const user = getStoredUser();
  const availCredits = analytics?.available_ai_credits ?? 0;
  const maxCredits = subscription?.plan?.monthly_ai_credits || 250;
  const creditPct = Math.min(100, Math.round((availCredits / Math.max(1, maxCredits)) * 100));
  const pendingApprovals = analytics?.videos_awaiting_approval ?? 0;
  const unreadNotifs = notifications.filter((n) => !n.is_read).length;

  const filteredModules = searchQuery.trim()
    ? MODULES.filter((m) => m.label.toLowerCase().includes(searchQuery.toLowerCase()))
    : MODULES;

  const group1 = ["workspaces", "niches", "campaigns", "research", "competitors"];
  const group2 = ["scripts", "avatars", "generator", "editor", "approvals", "library"];

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Bar */}
      <header className="h-16 px-5 bg-[#080F2A]/95 backdrop-blur border-b border-indigo-500/20 flex items-center justify-between gap-4 sticky top-0 z-30">
        <div className="flex items-center gap-3 w-64 shrink-0">
          <div className="w-9 h-9 rounded-xl electric-gradient flex items-center justify-center">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-base leading-tight">OmniStudio AI</div>
            <div className="text-[10px] text-purple-300 tracking-wide">Create • Automate • Grow</div>
          </div>
        </div>

        <div className="flex-1 max-w-xl hidden md:block">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && filteredModules.length > 0) {
                  setActiveModule(filteredModules[0].id);
                  setSearchQuery("");
                }
              }}
              placeholder="Search anything..."
              className="w-full pl-10 pr-4 py-2 rounded-full bg-[#0E173B] border border-indigo-500/25 text-xs text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-purple-400"
            />
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setActiveModule("help")}
            title="Help Guide"
            className={`px-3 py-1.5 rounded-full border text-xs font-medium flex items-center gap-1.5 transition ${
              activeModule === "help"
                ? "electric-gradient text-white border-transparent"
                : "bg-[#0E173B] border-indigo-500/25 text-slate-300 hover:text-white"
            }`}
          >
            <HelpCircle className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Help Guide</span>
          </button>

          <button
            onClick={toggleTheme}
            title="Toggle Dark / Light Theme"
            className="p-2 rounded-full bg-[#0E173B] border border-indigo-500/20 text-slate-300 hover:text-white"
          >
            {lightMode ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
          </button>

          <button
            onClick={() => setActiveModule("notifications")}
            className="p-2 rounded-full bg-[#0E173B] border border-indigo-500/20 text-slate-300 hover:text-white relative"
          >
            <Bell className="w-4 h-4" />
            {unreadNotifs > 0 && (
              <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-500 text-[10px] font-bold flex items-center justify-center text-white">
                {unreadNotifs}
              </span>
            )}
          </button>

          {user?.is_super_admin && (
            <button
              onClick={() => router.push("/admin")}
              className="px-3 py-1.5 rounded-full bg-purple-600/25 border border-purple-500/40 text-xs font-medium text-purple-200 hover:bg-purple-600/40"
            >
              Super Admin
            </button>
          )}

          <div className="flex items-center gap-2.5 pl-2 border-l border-slate-800">
            <div className="w-8 h-8 rounded-full electric-gradient flex items-center justify-center text-xs font-bold text-white">
              {(user?.full_name || "U").slice(0, 1).toUpperCase()}
            </div>
            <div className="hidden sm:block leading-tight">
              <div className="text-xs font-semibold">{user?.full_name || "Workspace Owner"}</div>
              <div className="text-[10px] text-purple-300">{subscription?.plan?.name || "Free Trial"}</div>
            </div>
            <button
              onClick={() => {
                clearAuthTokens();
                router.push("/");
              }}
              title="Sign Out"
              className="p-1.5 text-slate-400 hover:text-red-300"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      <div className="flex-1 flex">
        {/* Left Navigation Sidebar */}
        <aside className="w-64 bg-[#070E27]/95 border-r border-indigo-500/20 p-3.5 flex flex-col justify-between shrink-0">
          <nav className="space-y-1 overflow-y-auto pr-1 max-h-[calc(100vh-230px)]">
            {filteredModules.map((m) => (
              <button
                key={m.id}
                onClick={() => setActiveModule(m.id)}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs transition ${
                  activeModule === m.id
                    ? "electric-gradient text-white font-semibold"
                    : "text-slate-300 hover:bg-indigo-950/70 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <m.icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{m.label}</span>
                </span>
                {m.id === "approvals" && pendingApprovals > 0 && (
                  <span className="px-1.5 py-0.5 rounded-full bg-red-500 text-white text-[10px] font-bold">
                    {pendingApprovals}
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Bottom AI Credits & Upgrade Card */}
          <div className="mt-4 p-3.5 rounded-2xl bg-[#0D163A] border border-purple-500/25 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-1.5 font-semibold text-amber-300">
                <Zap className="w-3.5 h-3.5" /> AI Credits
              </span>
              <span className="text-slate-300 font-medium">
                {availCredits.toLocaleString()} / {maxCredits.toLocaleString()}
              </span>
            </div>
            <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
              <div className="h-full electric-gradient rounded-full" style={{ width: `${creditPct}%` }} />
            </div>
            <button
              onClick={() => setActiveModule("billing")}
              className="w-full py-2 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-xs font-semibold flex items-center justify-center gap-1.5 hover:opacity-95 transition"
            >
              <Crown className="w-3.5 h-3.5 text-amber-300" /> Upgrade Plan
            </button>
          </div>
        </aside>

        {/* Main Workspace Canvas */}
        <main className="flex-1 p-5 lg:p-6 overflow-y-auto space-y-5">
          {activeModule !== "overview" && (
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-xl font-bold">
                  {MODULES.find((m) => m.id === activeModule)?.label || "Dashboard"}
                </h1>
                <p className="text-xs text-slate-400">
                  {user?.organization_name || "Organization Workspace"} · Role: {user?.role}
                </p>
              </div>
              <button
                onClick={() => setActiveModule("overview")}
                className="text-xs px-3 py-1.5 rounded-lg bg-[#0E173B] border border-indigo-500/30 text-slate-200 hover:border-purple-400"
              >
                ← Back to Overview
              </button>
            </div>
          )}

          {toast && (
            <div
              className={`p-3 rounded-xl text-xs border ${
                toast.err
                  ? "bg-red-500/15 border-red-500/40 text-red-300"
                  : "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
              }`}
            >
              {toast.msg}
            </div>
          )}

          {activeModule === "overview" ? (
            <HeroDashboardOverview
              userName={user?.full_name || "Creator"}
              analytics={analytics}
              campaigns={campaigns}
              editedVideos={editedVideos}
              approvals={approvals}
              calendarItems={calendarItems}
              onNavigate={setActiveModule}
            />
          ) : activeModule === "help" ? (
            <HelpGuide onNavigate={setActiveModule} />
          ) : group1.includes(activeModule) ? (
            <OverviewAndPipeline
              activeModule={activeModule}
              analytics={analytics}
              workspaces={workspaces}
              niches={niches}
              campaigns={campaigns}
              topics={topics}
              competitors={competitors}
              reports={reports}
              onRefresh={loadAll}
              onNotify={notify}
            />
          ) : group2.includes(activeModule) ? (
            <StudioAndApprovals
              activeModule={activeModule}
              workspaces={workspaces}
              scripts={scripts}
              avatars={avatars}
              videos={videos}
              editedVideos={editedVideos}
              approvals={approvals}
              onRefresh={loadAll}
              onNotify={notify}
            />
          ) : (
            <PublishingAndBilling
              activeModule={activeModule}
              socialAccounts={socialAccounts}
              calendarItems={calendarItems}
              approvals={approvals}
              plans={plans}
              subscription={subscription}
              invoices={invoices}
              credentials={credentials}
              team={team}
              notifications={notifications}
              analytics={analytics}
              onRefresh={loadAll}
              onNotify={notify}
            />
          )}
        </main>
      </div>
    </div>
  );
}
