"use client";

import React, { useEffect, useRef, useState, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "@/store/authStore";
import { useQuery } from "@tanstack/react-query";
import {
  createPublication,
  getMyPublications,
  getPublicationStatus,
  startAnalysis,
  uploadVideo,
  publishPublication,
} from "@/lib/publicationService";
import type { PublicationDto } from "@/lib/types";

// ── Helpers ────────────────────────────────────────────────
const TAG_SUGGESTIONS = [
  "Submission", "Guard", "Takedown", "Sweep", "Escape",
  "Pass", "Mount", "Back", "Armbar", "Choke", "Leg Lock",
];

function Toggle({ on, onToggle }: { on: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      style={{
        width: 36, height: 20, borderRadius: 999,
        background: on ? "#68dbae" : "#353437",
        position: "relative", border: "none", cursor: "pointer",
        transition: "background 0.2s",
      }}
    >
      <span style={{
        position: "absolute", top: 3,
        left: on ? "calc(100% - 17px)" : 3,
        width: 14, height: 14, borderRadius: "50%",
        background: on ? "#003121" : "#87948c",
        transition: "left 0.2s",
        display: "block",
      }} />
    </button>
  );
}

function StatusDot({ status }: { status: string }) {
  const color = status === "COMPLETED" ? "#68dbae" : status === "PROCESSING" ? "#f5a623" : status === "ERROR" ? "#ffb4ab" : "#87948c";
  return <span style={{ width: 6, height: 6, borderRadius: "50%", background: color, flexShrink: 0, display: "inline-block" }} />;
}

function statusBadgeStyle(status: string): React.CSSProperties {
  if (status === "COMPLETED") return { color: "#68dbae" };
  if (status === "PROCESSING") return { color: "#f5a623" };
  if (status === "ERROR")      return { color: "#ffb4ab" };
  return { color: "#87948c" };
}

// ── Page ───────────────────────────────────────────────────
export default function StudioPage() {
  const router = useRouter();
  const { user } = useAuthStore();
  const queryClient = useQueryClient();
  const [mounted, setMounted] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const urlInputRef = useRef<HTMLInputElement>(null);

  // Form state
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [videoUrl, setVideoUrl] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [autoTag, setAutoTag] = useState(true);
  const [biometric, setBiometric] = useState(false);
  const [fileSelected, setFileSelected] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => { if (mounted && !user) router.replace("/login"); }, [mounted, user, router]);

  // Upload mutation: creates publication then starts analysis
  const submitMutation = useMutation({
    mutationFn: async () => {
      let resolvedUrl = videoUrl;

      // Local file: upload to backend shared storage first, get back local:<uuid>.mp4
      if (!resolvedUrl && fileSelected) {
        const { videoUrl: uploadedUrl } = await uploadVideo(fileSelected);
        resolvedUrl = uploadedUrl;
      }

      if (!resolvedUrl) throw new Error("Please provide a video URL or select a file.");

      const pub = await createPublication({
        title: (title || fileSelected?.name || "Training Session").slice(0, 60),
        description: description || "BJJ training session",
        videoUrl: resolvedUrl,
        tags,
      });
      // Auto-start analysis after creation
      await startAnalysis(pub.id, autoTag, biometric);
      return pub;
    },
    onSuccess: (pub) => {
      router.push(`/analysis/${pub.id}`);
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { message?: string } }; message?: string })
        ?.response?.data?.message || (err as { message?: string })?.message;
      setError(msg || "Upload failed. Please try again.");
    },
  });

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files[0];
    if (f && f.type.startsWith("video/")) {
      setFileSelected(f);
      if (!title) setTitle(f.name.replace(/\.[^.]+$/, ""));
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) {
      setFileSelected(f);
      if (!title) setTitle(f.name.replace(/\.[^.]+$/, ""));
    }
  };

  const addTag = (t: string) => {
    const clean = t.trim();
    if (clean && !tags.includes(clean)) setTags(ts => [...ts, clean]);
    setTagInput("");
  };

  const removeTag = (t: string) => setTags(ts => ts.filter(x => x !== t));

  const handleTagKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addTag(tagInput); }
  };

  const publishMutation = useMutation({
    mutationFn: (id: number) => publishPublication(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["myPublications"] }),
  });

  // Fetch all sessions for "Recent Sessions" section
  const { data: sessions } = useQuery<PublicationDto[]>({
    queryKey: ["myPublications"],
    queryFn: getMyPublications,
    enabled: !!user,
    refetchInterval: (query) => {
      const pubs = query.state.data ?? [];
      return pubs.some(p => p.status === "PROCESSING") ? 5000 : false;
    },
  });

  if (!mounted || !user) return null;

  return (
    <div style={{ background: "#131315", minHeight: "100vh", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif" }}>

      {/* ── Top bar ── */}
      <header
        style={{ position: "fixed", top: 0, width: "100%", zIndex: 50, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 1.5rem", height: 64, background: "rgba(19,19,21,0.85)", backdropFilter: "blur(12px)", borderBottom: "1px solid rgba(61,73,67,0.1)" }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button onClick={() => router.push("/")} style={{ background: "none", border: "none", color: "#e5e1e4", cursor: "pointer", lineHeight: 1 }}>
            <span className="material-symbols-outlined">close</span>
          </button>
          <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 900, fontSize: "1rem", letterSpacing: "0.2em", textTransform: "uppercase" }}>STUDIO</span>
        </div>
        <button
          disabled={submitMutation.isPending}
          onClick={() => { setError(""); submitMutation.mutate(); }}
          style={{ background: "none", border: "none", color: "#68dbae", cursor: "pointer", lineHeight: 1 }}
          title="Submit"
        >
          <span className="material-symbols-outlined">check</span>
        </button>
      </header>

      {/* ── Main ── */}
      <main style={{ maxWidth: 960, margin: "0 auto", padding: "6rem 1.5rem 4rem" }}>

        {/* Editorial header */}
        <div style={{ marginBottom: "3rem" }}>
          <span style={{ fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.2em", color: "#68dbae", display: "block", marginBottom: 8 }}>
            Analyze Engine v2.0
          </span>
          <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "clamp(2rem,6vw,3rem)", textTransform: "uppercase", lineHeight: 1, color: "#e5e1e4", margin: 0 }}>
            Upload &amp; Analyze
          </h2>
          <div style={{ height: 3, width: 48, background: "#68dbae", marginTop: 16 }} />
        </div>

        {/* Bento grid */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(12, 1fr)", gap: "1.5rem" }}>

          {/* ── Col 1: Source + Settings ── */}
          <section style={{ gridColumn: "span 12 / span 12", gridColumnEnd: "span 4" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr", gap: "1rem" }}>

              {/* Source selection */}
              <div style={{ background: "#1b1b1d", padding: "1.5rem", borderRadius: 4 }}>
                <h3 style={{ fontSize: "0.6875rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "1.25rem" }}>
                  Source Selection
                </h3>
                <nav style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {[
                    { icon: "upload_file", label: "Local File",      active: !videoUrl },
                    { icon: "smart_display", label: "YouTube Link",  active: videoUrl.includes("youtube") || videoUrl.includes("youtu.be") },
                    { icon: "link", label: "Direct URL",             active: videoUrl && !videoUrl.includes("youtube") },
                  ].map(s => (
                    <button
                      key={s.label}
                      type="button"
                      onClick={() => {
                          if (s.label === "Local File") {
                            setVideoUrl("");
                            fileInputRef.current?.click();
                          } else {
                            setFileSelected(null);
                            setTimeout(() => urlInputRef.current?.focus(), 50);
                          }
                        }}
                      style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0.85rem 1rem", borderRadius: 2, background: s.active ? "rgba(104,219,174,0.08)" : "transparent", border: s.active ? "1px solid rgba(104,219,174,0.2)" : "1px solid transparent", color: s.active ? "#68dbae" : "#87948c", cursor: "pointer", transition: "all 0.15s" }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                        <span className="material-symbols-outlined" style={{ fontSize: 18 }}>{s.icon}</span>
                        <span style={{ fontWeight: 700, fontSize: "0.8125rem" }}>{s.label}</span>
                      </div>
                      {s.active && <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#68dbae", display: "inline-block" }} />}
                    </button>
                  ))}
                </nav>
                <input ref={fileInputRef} type="file" accept="video/*" style={{ display: "none" }} onChange={handleFileSelect} />
              </div>


            </div>
          </section>

          {/* ── Col 2: Drop zone ── */}
          <section style={{ gridColumn: "span 12 / span 12", gridColumnEnd: "span 8" }}>
            <div
              onDragOver={e => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleFileDrop}
              onClick={() => !videoUrl && fileInputRef.current?.click()}
              style={{
                position: "relative", background: "#1b1b1d",
                border: `2px dashed ${dragOver || fileSelected ? "rgba(104,219,174,0.6)" : "rgba(61,73,67,0.4)"}`,
                borderRadius: 4, display: "flex", flexDirection: "column", alignItems: "center",
                justifyContent: "center", padding: "3rem 2rem", minHeight: 300, textAlign: "center",
                cursor: "pointer", transition: "border-color 0.3s",
              }}
            >
              {fileSelected ? (
                <>
                  <span className="material-symbols-outlined icon-filled" style={{ fontSize: 40, color: "#68dbae", marginBottom: 12 }}>video_file</span>
                  <p style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1.1rem", textTransform: "uppercase", letterSpacing: "0.05em", color: "#e5e1e4", marginBottom: 4 }}>
                    {fileSelected.name}
                  </p>
                  <p style={{ color: "#87948c", fontSize: "0.8125rem" }}>
                    {(fileSelected.size / 1024 / 1024).toFixed(1)} MB
                  </p>
                  <button
                    type="button"
                    onClick={e => { e.stopPropagation(); setFileSelected(null); }}
                    style={{ marginTop: 12, background: "none", border: "1px solid rgba(61,73,67,0.4)", color: "#87948c", padding: "0.4rem 0.75rem", borderRadius: 2, cursor: "pointer", fontSize: "0.6875rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em" }}
                  >
                    Remove
                  </button>
                </>
              ) : (
                <>
                  <div style={{ width: 72, height: 72, borderRadius: "50%", background: "rgba(104,219,174,0.08)", display: "flex", alignItems: "center", justifyContent: "center", marginBottom: 16, transition: "transform 0.2s" }}>
                    <span className="material-symbols-outlined icon-filled" style={{ fontSize: 36, color: "#68dbae" }}>add_circle</span>
                  </div>
                  <h4 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1.2rem", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: 8 }}>
                    Drop your session here
                  </h4>
                  <p style={{ color: "#87948c", fontSize: "0.875rem", maxWidth: 320, lineHeight: 1.6, marginBottom: 16 }}>
                    Drag and drop MP4, MOV or AVI files — or paste a YouTube / direct URL below.
                  </p>
                  <button
                    type="button"
                    onClick={e => { e.stopPropagation(); fileInputRef.current?.click(); }}
                    style={{ padding: "0.6rem 1.5rem", background: "#2a2a2c", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontSize: "0.6875rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em", borderRadius: 2, cursor: "pointer" }}
                  >
                    Browse Files
                  </button>
                </>
              )}
            </div>

            {/* Video URL input */}
            <div style={{ marginTop: "1rem" }}>
              <label style={{ display: "block", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em", color: "#87948c", marginBottom: 6 }}>
                Or paste a video URL (YouTube, direct MP4…)
              </label>
              <input
                ref={urlInputRef}
                type="url"
                value={videoUrl}
                onChange={e => setVideoUrl(e.target.value)}
                placeholder="https://youtube.com/watch?v=..."
                style={{ width: "100%", background: "#201f21", border: "none", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.875rem", padding: "0.85rem 1rem", outline: "none", borderRadius: 2 }}
                onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.4)")}
                onBlur={e => (e.currentTarget.style.boxShadow = "none")}
              />
            </div>
          </section>

          {/* ── Metadata row ── */}
          <section style={{ gridColumn: "1 / -1", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "1.5rem", marginTop: 8 }}>

            {/* Left: title + description */}
            <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
              <div>
                <label style={labelStyle}>Session Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                  placeholder="Rolling at Renzo's — Blue Belt Sparring"
                  style={{ width: "100%", background: "#201f21", border: "none", color: "#e5e1e4", fontFamily: "'Space Grotesk', sans-serif", fontSize: "1.1rem", fontWeight: 600, padding: "0.9rem 1rem", outline: "none", borderRadius: 2 }}
                  onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                  onBlur={e => (e.currentTarget.style.boxShadow = "none")}
                />
              </div>
              <div>
                <label style={labelStyle}>Technical Notes</label>
                <textarea
                  value={description}
                  onChange={e => setDescription(e.target.value)}
                  placeholder="Describe the session, techniques practiced, focus areas..."
                  rows={4}
                  style={{ width: "100%", background: "#201f21", border: "none", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.875rem", lineHeight: 1.6, padding: "0.9rem 1rem", outline: "none", resize: "none", borderRadius: 2 }}
                  onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                  onBlur={e => (e.currentTarget.style.boxShadow = "none")}
                />
              </div>
            </div>

            {/* Right: tags + info */}
            <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
              <div>
                <label style={labelStyle}>Taxonomy Tags</label>
                {/* Tag pills */}
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 8 }}>
                  {tags.map(t => (
                    <span key={t} style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "0.25rem 0.6rem", borderRadius: 2, background: "rgba(104,219,174,0.12)", border: "1px solid rgba(104,219,174,0.25)", color: "#68dbae", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em" }}>
                      <span style={{ width: 5, height: 5, borderRadius: "50%", background: "#68dbae", display: "inline-block" }} />
                      {t}
                      <button type="button" onClick={() => removeTag(t)} style={{ background: "none", border: "none", color: "#68dbae", cursor: "pointer", padding: 0, lineHeight: 1, marginLeft: 2 }}>
                        <span className="material-symbols-outlined" style={{ fontSize: 12 }}>close</span>
                      </button>
                    </span>
                  ))}
                  {/* Input */}
                  <input
                    type="text"
                    value={tagInput}
                    onChange={e => setTagInput(e.target.value)}
                    onKeyDown={handleTagKeyDown}
                    placeholder="+ Add tag"
                    style={{ padding: "0.25rem 0.6rem", background: "transparent", border: "1px dashed rgba(61,73,67,0.6)", color: "#87948c", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", outline: "none", borderRadius: 2, minWidth: 80 }}
                    onFocus={e => (e.currentTarget.style.borderColor = "rgba(104,219,174,0.5)")}
                    onBlur={e => { e.currentTarget.style.borderColor = "rgba(61,73,67,0.6)"; if (tagInput.trim()) addTag(tagInput); }}
                  />
                </div>
                {/* Suggestions */}
                <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                  {TAG_SUGGESTIONS.filter(s => !tags.includes(s)).slice(0, 7).map(s => (
                    <button key={s} type="button" onClick={() => addTag(s)} style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em", color: "#47464c", background: "transparent", border: "1px solid rgba(61,73,67,0.3)", padding: "0.2rem 0.5rem", borderRadius: 2, cursor: "pointer", transition: "all 0.15s" }}
                      onMouseEnter={e => { (e.currentTarget as HTMLElement).style.color = "#68dbae"; (e.currentTarget as HTMLElement).style.borderColor = "rgba(104,219,174,0.3)"; }}
                      onMouseLeave={e => { (e.currentTarget as HTMLElement).style.color = "#47464c"; (e.currentTarget as HTMLElement).style.borderColor = "rgba(61,73,67,0.3)"; }}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>

              {/* AI Info card */}
              <div style={{ padding: "1.25rem", background: "#1b1b1d", borderRadius: 4, borderLeft: "2px solid #68dbae" }}>
                <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
                  <span className="material-symbols-outlined" style={{ color: "#68dbae", fontSize: 20 }}>info</span>
                  <div>
                    <h5 style={{ fontSize: "0.6875rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", marginBottom: 4 }}>
                      AI Analysis Ready
                    </h5>
                    <p style={{ fontSize: "0.75rem", color: "#bccac1", lineHeight: 1.5 }}>
                      YOLOv11 pose detection + RAG biomechanical coaching. Analysis runs asynchronously — results appear in ~60–120 seconds.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </section>
        </div>

        {/* Error */}
        {error && (
          <div style={{ marginTop: "1.5rem", padding: "0.85rem 1rem", background: "rgba(147,0,10,0.15)", border: "1px solid rgba(255,180,171,0.3)", borderRadius: 4, color: "#ffb4ab", fontSize: "0.8125rem" }}>
            {error}
          </div>
        )}

        {/* CTA */}
        <div style={{ marginTop: "3rem", display: "flex", justifyContent: "center" }}>
          <button
            type="button"
            onClick={() => { setError(""); submitMutation.mutate(); }}
            disabled={submitMutation.isPending || (!fileSelected && !videoUrl)}
            style={{
              display: "flex", alignItems: "center", gap: 10,
              padding: "1.2rem 3rem",
              background: submitMutation.isPending ? "#353437" : "#68dbae",
              color: "#003121",
              fontFamily: "'Space Grotesk', sans-serif", fontWeight: 900,
              fontSize: "0.875rem", textTransform: "uppercase", letterSpacing: "0.15em",
              border: "none", borderRadius: 2, cursor: submitMutation.isPending || (!fileSelected && !videoUrl) ? "not-allowed" : "pointer",
              opacity: (!fileSelected && !videoUrl) ? 0.4 : 1,
              transition: "all 0.2s",
            }}
          >
            {submitMutation.isPending ? (
              <>
                <span className="material-symbols-outlined" style={{ fontSize: 18, animation: "spin 1s linear infinite" }}>autorenew</span>
                Uploading &amp; Queuing Analysis…
              </>
            ) : (
              <>
                Start AI Analysis
                <span className="material-symbols-outlined" style={{ fontSize: 18 }}>arrow_forward</span>
              </>
            )}
          </button>
        </div>
      </main>

      {/* ── Recent Sessions ── */}
      {sessions && sessions.length > 0 && (
        <section style={{ marginTop: "4rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: "1.5rem" }}>
            <h3 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.875rem", textTransform: "uppercase", letterSpacing: "0.15em", margin: 0 }}>
              Recent Sessions
            </h3>
            <div style={{ height: 1, flex: 1, background: "rgba(61,73,67,0.2)" }} />
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {sessions.slice(0, 8).map(pub => (
              <div
                key={pub.id}
                style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0.85rem 1rem", background: "#1b1b1d", borderRadius: 4, border: "1px solid rgba(61,73,67,0.1)" }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 12, flex: 1, minWidth: 0 }}>
                  <StatusDot status={pub.status as string} />
                  <span style={{ fontSize: "0.875rem", fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {pub.title}
                  </span>
                  {pub.primaryDetectedClass && (
                    <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.08em", color: "#68dbae", background: "rgba(104,219,174,0.1)", padding: "0.15rem 0.5rem", borderRadius: 2, flexShrink: 0 }}>
                      {pub.primaryDetectedClass}
                    </span>
                  )}
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 12, flexShrink: 0 }}>
                  <span style={{ fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", ...statusBadgeStyle(pub.status as string) }}>
                    {pub.status === "PROCESSING" && (
                      <span className="material-symbols-outlined" style={{ fontSize: 10, animation: "spin 1s linear infinite", marginRight: 3, verticalAlign: "middle" }}>autorenew</span>
                    )}
                    {pub.status}
                  </span>
                  {pub.status === "COMPLETED" && (
                    <>
                      <button
                        onClick={() => publishMutation.mutate(pub.id)}
                        disabled={publishMutation.isPending}
                        style={{ background: pub.published ? "rgba(104,219,174,0.1)" : "none", border: "1px solid rgba(104,219,174,0.3)", color: "#68dbae", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.5625rem", textTransform: "uppercase", letterSpacing: "0.1em", padding: "0.3rem 0.6rem", borderRadius: 2, cursor: "pointer", display: "flex", alignItems: "center", gap: 3 }}
                      >
                        <span className="material-symbols-outlined" style={{ fontSize: 10 }}>{pub.published ? "visibility_off" : "publish"}</span>
                        {pub.published ? "Unpublish" : "Publish"}
                      </button>
                      <button
                        onClick={() => router.push(`/analysis/${pub.id}`)}
                        style={{ background: "none", border: "1px solid rgba(61,73,67,0.3)", color: "#87948c", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.5625rem", textTransform: "uppercase", letterSpacing: "0.1em", padding: "0.3rem 0.6rem", borderRadius: 2, cursor: "pointer" }}
                      >
                        View
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}

const labelStyle: React.CSSProperties = {
  display: "block",
  fontSize: "0.625rem",
  fontFamily: "'Manrope', sans-serif",
  fontWeight: 700,
  textTransform: "uppercase",
  letterSpacing: "0.15em",
  color: "#87948c",
  marginBottom: 8,
};
