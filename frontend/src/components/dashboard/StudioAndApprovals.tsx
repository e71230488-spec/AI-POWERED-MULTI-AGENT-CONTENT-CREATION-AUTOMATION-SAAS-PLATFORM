"use client";

import { useState } from "react";
import { apiRequest, getAccessToken } from "@/lib/api";
import { FileText, UserCheck, Film, Scissors, CheckCircle, XCircle, Library, Volume2, Download } from "lucide-react";

interface Props {
  activeModule: string;
  workspaces: any[];
  scripts: any[];
  avatars: any[];
  videos: any[];
  editedVideos: any[];
  approvals: any[];
  onRefresh: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function StudioAndApprovals({
  activeModule,
  workspaces,
  scripts,
  avatars,
  videos,
  editedVideos,
  approvals,
  onRefresh,
  onNotify,
}: Props) {
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [format, setFormat] = useState<"short_form" | "long_form">("short_form");
  const [platform, setPlatform] = useState("youtube_shorts");

  const [avatarName, setAvatarName] = useState("");
  const [avatarProvider, setAvatarProvider] = useState("heygen");
  const [avatarExtId, setAvatarExtId] = useState("");

  const [genScriptId, setGenScriptId] = useState(scripts[0]?.id || "");
  const [genProvider, setGenProvider] = useState("ffmpeg_storyboard");
  const [genFormat, setGenFormat] = useState<"short_form" | "long_form">("short_form");
  const [genAspect, setGenAspect] = useState<"9:16" | "16:9">("9:16");
  const [genDuration, setGenDuration] = useState(12);
  const [genAvatarId, setGenAvatarId] = useState("");
  const [voScriptId, setVoScriptId] = useState(scripts[0]?.id || "");
  const [voProvider, setVoProvider] = useState("elevenlabs");
  const [voVoiceId, setVoVoiceId] = useState("21m00Tcm4TlvDq8ikWAM");
  const [editWatermark, setEditWatermark] = useState("");
  const [editSilence, setEditSilence] = useState(true);
  const [editLoudnorm, setEditLoudnorm] = useState(true);
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string>("");

  async function downloadOrPreview(storageKey: string, filename: string, preview = false) {
    try {
      const token = getAccessToken();
      const res = await fetch(`/api/v1/media/download?key=${encodeURIComponent(storageKey)}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error("Unable to fetch media asset");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      if (preview) {
        setPreviewBlobUrl(url);
      } else {
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        a.click();
      }
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function generateVoiceover(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/voiceovers/generate", {
        method: "POST",
        body: JSON.stringify({
          script_id: voScriptId || scripts[0]?.id,
          provider: voProvider,
          voice_id: voVoiceId,
        }),
      });
      onNotify("AI voiceover generated.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function createScript(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/scripts/generate", {
        method: "POST",
        body: JSON.stringify({
          workspace_id: workspaces[0]?.id,
          title,
          topic_summary: summary,
          target_format: format,
          platform,
        }),
      });
      setTitle("");
      setSummary("");
      onNotify("Script generated.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function registerAvatar(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/avatars/custom", {
        method: "POST",
        body: JSON.stringify({
          name: avatarName,
          provider: avatarProvider,
          external_avatar_id: avatarExtId,
          is_authorized: true,
        }),
      });
      setAvatarName("");
      setAvatarExtId("");
      onNotify("Authorized custom avatar registered.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function generateVideo(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/videos/generate", {
        method: "POST",
        body: JSON.stringify({
          script_id: genScriptId || scripts[0]?.id,
          video_format: genFormat,
          aspect_ratio: genAspect,
          target_platform: genFormat === "short_form" ? "youtube_shorts" : "youtube",
          provider: genProvider,
          duration_seconds: genDuration,
          avatar_id: genAvatarId || null,
          watermark_text: editWatermark || null,
        }),
      });
      onNotify("Video generated successfully.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function runEditor(videoId: string, aspect: string) {
    try {
      await apiRequest(`/videos/${videoId}/edit`, {
        method: "POST",
        body: JSON.stringify({
          aspect_ratio: aspect,
          export_platform: aspect === "9:16" ? "youtube_shorts" : "youtube",
          remove_silence: editSilence,
          normalize_audio: editLoudnorm,
          watermark_text: editWatermark || null,
        }),
      });
      onNotify("FFmpeg automated editing complete.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function sendForApproval(editedId: string) {
    try {
      await apiRequest("/approvals", {
        method: "POST",
        body: JSON.stringify({ edited_video_id: editedId, target_platforms: ["youtube"] }),
      });
      onNotify("Submitted to Approval Center.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  async function decideApproval(id: string, decision: string) {
    try {
      await apiRequest(`/approvals/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, notes: `Reviewer decision: ${decision}` }),
      });
      onNotify(`Approval marked '${decision}'.`);
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, true);
    }
  }

  if (activeModule === "scripts") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={createScript} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><FileText className="w-4 h-4 text-purple-400" /> AI Script Generator</h3>
          <input required placeholder="Video Title" value={title} onChange={(e) => setTitle(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <textarea required rows={4} placeholder="Topic angle, product, or key takeaways..." value={summary} onChange={(e) => setSummary(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <div className="grid grid-cols-2 gap-3">
            <select value={format} onChange={(e) => setFormat(e.target.value as any)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              <option value="short_form">Short-Form Script</option>
              <option value="long_form">Long-Form Chaptered</option>
            </select>
            <input value={platform} onChange={(e) => setPlatform(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          </div>
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Generate Script</button>
        </form>

        <div className="saas-card p-6 space-y-3 max-h-[520px] overflow-y-auto">
          <h3 className="font-semibold">Generated Scripts</h3>
          {scripts.map((s) => (
            <div key={s.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800 space-y-1 text-xs">
              <div className="font-semibold text-sm">{s.title}</div>
              <div className="text-purple-300">Hook: {s.hook}</div>
              <p className="text-slate-300 line-clamp-3">{s.body}</p>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeModule === "avatars") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={registerAvatar} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><UserCheck className="w-4 h-4 text-purple-400" /> AI Avatar Studio</h3>
          <input required placeholder="Avatar Display Name" value={avatarName} onChange={(e) => setAvatarName(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <select value={avatarProvider} onChange={(e) => setAvatarProvider(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            <option value="heygen">HeyGen API v2</option>
            <option value="did">D-ID Presenter</option>
            <option value="custom">Custom Authorized</option>
          </select>
          <input required placeholder="External Provider Avatar ID" value={avatarExtId} onChange={(e) => setAvatarExtId(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Register Authorized Avatar</button>
        </form>
        <div className="saas-card p-6 space-y-3">
          <h3 className="font-semibold">Tenant Avatars</h3>
          {avatars.map((a) => (
            <div key={a.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between text-sm">
              <span>{a.name} ({a.provider})</span>
              <span className="text-xs text-emerald-300">{a.is_authorized ? "Authorized" : "Pending"}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeModule === "generator") {
    return (
      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={generateVideo} className="saas-card p-6 space-y-3">
          <h3 className="font-semibold flex items-center gap-2"><Film className="w-4 h-4 text-purple-400" /> AI Video Generator (Short &amp; Long-Form)</h3>
          <select value={genScriptId} onChange={(e) => setGenScriptId(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            {scripts.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <select value={genProvider} onChange={(e) => setGenProvider(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              <option value="ffmpeg_storyboard">FFmpeg Storyboard Engine</option>
              <option value="heygen">HeyGen Talking Avatar (API Key)</option>
              <option value="did">D-ID Talking Avatar (API Key)</option>
              <option value="runway">Runway Gen-3 (max 10s, API Key)</option>
            </select>
            <select value={genFormat} onChange={(e) => {
              const f = e.target.value as any;
              setGenFormat(f);
              setGenAspect(f === "short_form" ? "9:16" : "16:9");
            }} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              <option value="short_form">Short-Form (9:16)</option>
              <option value="long_form">Long-Form (16:9)</option>
            </select>
          </div>
          <input type="number" min={3} max={1800} value={genDuration} onChange={(e) => setGenDuration(Number(e.target.value))} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
          <select value={genAvatarId} onChange={(e) => setGenAvatarId(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
            <option value="">No Avatar (Storyboard / B-Roll)</option>
            {avatars.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.provider})</option>)}
          </select>
          <button type="submit" className="px-4 py-2 rounded-lg electric-gradient text-sm font-semibold">Generate Video</button>
        </form>

        <div className="space-y-6">
          <form onSubmit={generateVoiceover} className="saas-card p-6 space-y-3">
            <h3 className="font-semibold flex items-center gap-2"><Volume2 className="w-4 h-4 text-purple-400" /> AI Voiceover Generator</h3>
            <select value={voScriptId} onChange={(e) => setVoScriptId(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
              {scripts.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
            </select>
            <div className="grid grid-cols-2 gap-3">
              <select value={voProvider} onChange={(e) => setVoProvider(e.target.value)} className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm">
                <option value="elevenlabs">ElevenLabs TTS</option>
                <option value="openai_tts">OpenAI Audio TTS</option>
              </select>
              <input value={voVoiceId} onChange={(e) => setVoVoiceId(e.target.value)} placeholder="Voice ID" className="px-3 py-2 rounded-lg bg-[#05091A] border border-slate-700 text-sm" />
            </div>
            <button type="submit" className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm font-semibold">Synthesize Voiceover</button>
          </form>

          <div className="saas-card p-6 space-y-3">
            <h3 className="font-semibold">Raw Generated Videos</h3>
            {videos.map((v) => (
              <div key={v.id} className="p-3 rounded-xl bg-[#0B122E] border border-slate-800 flex justify-between items-center text-xs">
                <div>
                  <div className="font-medium text-sm">{v.video_format} ({v.aspect_ratio}) · {v.provider}</div>
                  <div className="text-slate-400">Status: {v.status} · {v.duration_seconds}s</div>
                </div>
                {v.raw_storage_key && (
                  <button onClick={() => runEditor(v.id, v.aspect_ratio)} className="px-3 py-1.5 rounded-lg electric-gradient">
                    Send to Editor
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (activeModule === "editor" || activeModule === "library") {
    return (
      <div className="saas-card p-6 space-y-4">
        <h3 className="font-semibold flex items-center gap-2">
          {activeModule === "editor" ? <Scissors className="w-4 h-4 text-purple-400" /> : <Library className="w-4 h-4 text-purple-400" />}
          {activeModule === "editor" ? "Automated FFmpeg Video Editing Studio" : "Tenant Content Library"}
        </h3>
        {activeModule === "editor" && (
          <div className="grid md:grid-cols-3 gap-3 p-3 rounded-xl bg-[#0B122E] border border-slate-800 text-xs">
            <input placeholder="Brand Watermark Text (optional)" value={editWatermark} onChange={(e) => setEditWatermark(e.target.value)} className="px-3 py-1.5 rounded bg-[#05091A] border border-slate-700" />
            <label className="flex items-center gap-2"><input type="checkbox" checked={editSilence} onChange={(e) => setEditSilence(e.target.checked)} /> Auto Silence Removal</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={editLoudnorm} onChange={(e) => setEditLoudnorm(e.target.checked)} /> Audio Loudnorm (-14 LUFS)</label>
          </div>
        )}
        {previewBlobUrl && (
          <div className="p-3 rounded-xl bg-[#05091A] border border-purple-500/40">
            <video src={previewBlobUrl} controls className="max-h-72 mx-auto rounded-lg" />
          </div>
        )}
        <div className="grid md:grid-cols-2 gap-4">
          {editedVideos.map((ev) => (
            <div key={ev.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="font-semibold text-sm">{ev.export_platform} ({ev.resolution})</span>
                <span className="px-2 py-0.5 rounded bg-purple-500/20 text-purple-300">{ev.status}</span>
              </div>
              <div className="text-slate-400">Size: {(ev.file_size_bytes / 1024).toFixed(1)} KB · Quality Passed: {String(ev.quality_report?.passed)}</div>
              <div className="flex flex-wrap gap-2 pt-1">
                {ev.edited_storage_key && (
                  <>
                    <button onClick={() => downloadOrPreview(ev.edited_storage_key, `${ev.id}.mp4`, true)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700">
                      Preview MP4
                    </button>
                    <button onClick={() => downloadOrPreview(ev.edited_storage_key, `${ev.id}.mp4`, false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 flex items-center gap-1">
                      <Download className="w-3 h-3" /> MP4
                    </button>
                  </>
                )}
                {ev.subtitle_key && (
                  <button onClick={() => downloadOrPreview(ev.subtitle_key, `${ev.id}.srt`, false)} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700">
                    SRT Subtitles
                  </button>
                )}
                {ev.status === "ready_for_approval" && (
                  <button onClick={() => sendForApproval(ev.id)} className="px-3 py-1.5 rounded-lg electric-gradient font-medium">
                    Request Human Approval
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Approval Center
  return (
    <div className="saas-card p-6 space-y-4">
      <h3 className="font-semibold">Human Approval Center (Mandatory Before Publish)</h3>
      {approvals.map((a) => (
        <div key={a.id} className="p-4 rounded-xl bg-[#0B122E] border border-slate-800 flex flex-wrap justify-between items-center gap-4">
          <div className="space-y-1">
            <div className="font-medium text-sm">Video {a.edited_video_id.slice(0, 8)} · Platforms: {(a.target_platforms || []).join(", ")}</div>
            <div className="text-xs text-slate-300">{a.caption_preview}</div>
            <div className="text-xs text-purple-300">Status: {a.status}</div>
          </div>
          {a.status === "pending" && (
            <div className="flex gap-2">
              <button onClick={() => decideApproval(a.id, "approved")} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold flex items-center gap-1">
                <CheckCircle className="w-3.5 h-3.5" /> Approve
              </button>
              <button onClick={() => decideApproval(a.id, "edit_requested")} className="px-3 py-1.5 rounded-lg bg-amber-600/80 text-xs font-semibold">
                Request Edit
              </button>
              <button onClick={() => decideApproval(a.id, "rejected")} className="px-3 py-1.5 rounded-lg bg-red-600/80 text-xs font-semibold flex items-center gap-1">
                <XCircle className="w-3.5 h-3.5" /> Reject
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
