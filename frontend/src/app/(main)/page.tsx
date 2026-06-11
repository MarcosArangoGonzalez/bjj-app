"use client";

import React, { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "@/store/authStore";
import { findPublications, getCombatStory, getMyPublications } from "@/lib/publicationService";
import type { PublicationDto, CombatBlock } from "@/lib/types";
import { extractYouTubeVideoId } from "@/lib/videoSources";
import Link from "next/link";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080";
const PAGE_SIZE = 12;

// ── Belt helpers ─────────────────────────────────────────────
const BELT_COLOR: Record<string, string> = {
  WHITE:  "#e5e1e4",
  BLUE:   "#3b6fd4",
  PURPLE: "#7e3fa0",
  BROWN:  "#6b3f1f",
  BLACK:  "#1a1a1a",
};

// ── Status badge ─────────────────────────────────────────────
function StatusBadge({ status }: { status: string }) {
  const map: Record<string, { label: string; color: string; bg: string }> = {
    UPLOADED:   { label: "Uploaded",   color: "#87948c", bg: "rgba(135,148,140,0.12)" },
    PROCESSING: { label: "Analyzing",  color: "#ffb95d", bg: "rgba(255,185,93,0.12)" },
    COMPLETED:  { label: "Analyzed",   color: "#68dbae", bg: "rgba(104,219,174,0.12)" },
    ERROR:      { label: "Error",      color: "#ffb4ab", bg: "rgba(255,180,171,0.12)" },
  };
  const s = map[status] ?? map.UPLOADED;
  return (
    <span style={{
      fontSize: "0.5625rem",
      fontFamily: "'Manrope', sans-serif",
      fontWeight: 700,
      textTransform: "uppercase",
      letterSpacing: "0.1em",
      color: s.color,
      background: s.bg,
      padding: "0.2rem 0.5rem",
      borderRadius: 2,
    }}>
      {status === "PROCESSING" && (
        <span className="material-symbols-outlined" style={{ fontSize: 10, verticalAlign: "middle", marginRight: 2, animation: "spin 1s linear infinite" }}>autorenew</span>
      )}
      {s.label}
    </span>
  );
}

// ── MiniTimeline ──────────────────────────────────────────
const MINI_COLORS: Record<string, string> = {
  side_control: "#2563eb", mount: "#1d4ed8", back: "#1e40af",
  closed_guard: "#3b82f6", open_guard: "#60a5fa", half_guard: "#3b82f6",
  kimura: "#dc2626", armbar: "#b91c1c", rear_naked_choke: "#dc2626",
  triangle_choke: "#ef4444", heel_hook: "#991b1b",
  "guard pass": "#ea580c", takedown: "#d97706", sweep: "#f59e0b",
  scramble: "#6b7280",
};
function miniColor(label: string): string {
  const key = label.toLowerCase();
  for (const k of Object.keys(MINI_COLORS)) {
    if (key.includes(k)) return MINI_COLORS[k];
  }
  return "#4b5563";
}

function MiniTimeline({ pubId }: { pubId: number }) {
  const { data: story } = useQuery<CombatBlock[]>({
    queryKey: ["story", pubId],
    queryFn: () => getCombatStory(pubId),
  });

  if (!story || story.length === 0) return null;

  const lastB = story[story.length - 1];
  const total = lastB ? (lastB.end ?? ((lastB.start_timestamp ?? 0) + lastB.duration)) : 1;
  return (
    <div style={{ display: "flex", height: 5, borderRadius: 2, overflow: "hidden", marginTop: "0.6rem" }}>
      {story.map((b, i) => (
        <div
          key={i}
          style={{ height: "100%", width: `${(b.duration / total) * 100}%`, background: miniColor(b.technique || b.label) }}
          title={`${b.technique || b.label} · ${b.duration}s`}
        />
      ))}
    </div>
  );
}

function VideoThumbnail({ src, title }: { src: string; title: string }) {
  const [thumbnailUrl, setThumbnailUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;

    const video = document.createElement("video");
    video.preload = "metadata";
    video.muted = true;
    video.playsInline = true;
    video.crossOrigin = "anonymous";

    const cleanup = () => {
      video.pause();
      video.removeAttribute("src");
      video.load();
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };

    const captureFrame = () => {
      try {
        const canvas = document.createElement("canvas");
        canvas.width = video.videoWidth || 1280;
        canvas.height = video.videoHeight || 720;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          throw new Error("Canvas context unavailable");
        }
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        objectUrl = canvas.toDataURL("image/jpeg", 0.82);
        if (active) {
          setThumbnailUrl(objectUrl);
        }
      } catch {
        if (active) {
          setFailed(true);
        }
      } finally {
        cleanup();
      }
    };

    const handleLoadedData = () => {
      const targetTime = Math.min(Math.max(video.duration * 0.12, 0.4), 3);
      if (Number.isFinite(targetTime) && targetTime > 0) {
        video.currentTime = targetTime;
      } else {
        captureFrame();
      }
    };

    const handleSeeked = () => {
      captureFrame();
    };

    const handleError = () => {
      if (active) {
        setFailed(true);
      }
      cleanup();
    };

    setThumbnailUrl(null);
    setFailed(false);
    video.addEventListener("loadeddata", handleLoadedData);
    video.addEventListener("seeked", handleSeeked);
    video.addEventListener("error", handleError);
    video.src = src;

    return () => {
      active = false;
      video.removeEventListener("loadeddata", handleLoadedData);
      video.removeEventListener("seeked", handleSeeked);
      video.removeEventListener("error", handleError);
      cleanup();
    };
  }, [src]);

  if (thumbnailUrl && !failed) {
    return <img src={thumbnailUrl} alt={title} style={{ width: "100%", height: "100%", objectFit: "cover" }} />;
  }

  return (
    <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
      <span className="material-symbols-outlined" style={{ fontSize: 40, color: "#353437" }}>video_library</span>
    </div>
  );
}

// ── Publication card ─────────────────────────────────────────
function PublicationCard({ pub }: { pub: PublicationDto }) {
  const router = useRouter();
  const ytId = extractYouTubeVideoId(pub.videoUrl);
  const playbackUrl = pub.videoUrl?.startsWith("local:")
    ? `${API_BASE_URL}/api/v1/publications/${pub.id}/video`
    : pub.videoUrl;

  const thumb = ytId
    ? `https://img.youtube.com/vi/${ytId}/mqdefault.jpg`
    : null;

  // Only attempt VideoThumbnail for remote/streamable URLs — local: files may not
  // exist on disk yet (storage volume not mounted), which causes MIME errors in browser.
  const showVideoThumb = !!playbackUrl && !pub.videoUrl?.startsWith("local:");

  return (
    <div
      style={{ background: "#1b1b1d", borderRadius: 6, overflow: "hidden", cursor: "pointer", transition: "background 0.2s" }}
      onMouseEnter={e => (e.currentTarget.style.background = "#201f21")}
      onMouseLeave={e => (e.currentTarget.style.background = "#1b1b1d")}
      onClick={() => router.push(`/analysis/${pub.id}`)}
    >
      {/* Thumbnail */}
      <div style={{ aspectRatio: "16/9", background: "#0e0e10", position: "relative", overflow: "hidden" }}>
        {thumb ? (
          <img src={thumb} alt={pub.title} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        ) : showVideoThumb ? (
          <VideoThumbnail src={playbackUrl!} title={pub.title} />
        ) : (
          <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <span className="material-symbols-outlined" style={{ fontSize: 40, color: "#353437" }}>video_library</span>
          </div>
        )}
        {/* Gradient overlay */}
        <div style={{ position: "absolute", inset: 0, background: "linear-gradient(to top, rgba(19,19,21,0.8) 0%, transparent 60%)" }} />
        {/* Status */}
        <div style={{ position: "absolute", top: 10, left: 10 }}>
          <StatusBadge status={pub.status} />
        </div>
        {/* Play icon */}
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", opacity: 0.85 }}>
          <span className="material-symbols-outlined icon-filled" style={{ fontSize: 36, color: "#68dbae" }}>play_circle</span>
        </div>
        {/* Author */}
        {pub.authorName && (
          <div style={{ position: "absolute", bottom: 10, left: 10, display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{ width: 28, height: 28, borderRadius: "50%", background: "#353437", display: "flex", alignItems: "center", justifyContent: "center", border: "1.5px solid #68dbae", fontSize: "0.6rem", fontWeight: 700, color: "#68dbae" }}>
              {pub.authorName.charAt(0).toUpperCase()}
            </div>
            <span style={{ fontSize: "0.6875rem", fontWeight: 700, color: "#e5e1e4" }}>{pub.authorName}</span>
          </div>
        )}
      </div>

      {/* Body */}
      <div style={{ padding: "1rem" }}>
        <h3 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1rem", color: "#e5e1e4", marginBottom: "0.4rem", lineHeight: 1.3 }}>
          {pub.title}
        </h3>
        <p style={{ fontSize: "0.8125rem", color: "#bccac1", lineHeight: 1.5, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden", marginBottom: "0.75rem" }}>
          {pub.description}
        </p>
        {/* Tags */}
        {pub.tags?.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
            {pub.tags.slice(0, 3).map(tag => (
              <span key={tag} style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "#68dbae", background: "rgba(104,219,174,0.1)", border: "1px solid rgba(104,219,174,0.2)", padding: "0.15rem 0.4rem", borderRadius: 2 }}>
                {tag}
              </span>
            ))}
          </div>
        )}
        {/* Primary detected class */}
        {pub.primaryDetectedClass && (
          <p style={{ marginTop: "0.5rem", fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#ffb95d" }}>
            <span className="material-symbols-outlined" style={{ fontSize: 10, verticalAlign: "middle", marginRight: 2 }}>psychology</span>
            {pub.primaryDetectedClass.replace(/_/g, " ")}
          </p>
        )}
        {/* Mini combat timeline */}
        {pub.status === "COMPLETED" && <MiniTimeline pubId={pub.id} />}
      </div>
    </div>
  );
}

// ── Skeleton card ─────────────────────────────────────────────
function SkeletonCard() {
  return (
    <div style={{ background: "#1b1b1d", borderRadius: 6, overflow: "hidden" }}>
      <div style={{ aspectRatio: "16/9", background: "#201f21", animation: "pulse 1.5s ease-in-out infinite" }} />
      <div style={{ padding: "1rem", display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ height: 16, background: "#201f21", borderRadius: 2, width: "70%", animation: "pulse 1.5s ease-in-out infinite" }} />
        <div style={{ height: 12, background: "#201f21", borderRadius: 2, animation: "pulse 1.5s ease-in-out infinite" }} />
        <div style={{ height: 12, background: "#201f21", borderRadius: 2, width: "50%", animation: "pulse 1.5s ease-in-out infinite" }} />
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────
export default function HomePage() {
  const router = useRouter();
  const { user, clearAuth } = useAuthStore();
  const [mounted, setMounted] = useState(false);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeTags, setActiveTags] = useState<string[]>([]);
  const [page, setPage] = useState(0);

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => {
    if (mounted && !user) router.replace("/login");
  }, [mounted, user, router]);

  // Debounce search
  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 400);
    return () => clearTimeout(t);
  }, [search]);

  const { data: myPublications = [], isLoading: myLoading, isFetching: myFetching } = useQuery<PublicationDto[]>({
    queryKey: ["myPublications", user?.id],
    queryFn: getMyPublications,
    enabled: mounted && !!user,
  });

  const { data: publicBlock, isLoading: publicLoading, isFetching: publicFetching } = useQuery({
    queryKey: ["publications", debouncedSearch, activeTags],
    queryFn: () => findPublications({
      keywords: debouncedSearch || undefined,
      tags: activeTags.length > 0 ? activeTags : undefined,
      page: 0,
      size: 100,
    }),
    enabled: mounted && !!user,
    placeholderData: (prev) => prev,
  });

  const allPublications = Array.from(
    [...myPublications, ...(publicBlock?.items ?? [])].reduce((acc, pub) => {
      acc.set(pub.id, pub);
      return acc;
    }, new Map<number, PublicationDto>()).values()
  );

  const isLoading = myLoading || publicLoading;
  const isFetching = myFetching || publicFetching;

  const filteredPublications = allPublications.filter(pub => {
    const matchesKeywords = !debouncedSearch.trim()
      || pub.title.toLowerCase().includes(debouncedSearch.toLowerCase())
      || pub.description.toLowerCase().includes(debouncedSearch.toLowerCase())
      || pub.tags?.some(tag => tag.toLowerCase().includes(debouncedSearch.toLowerCase()))
      || pub.primaryDetectedClass?.toLowerCase().includes(debouncedSearch.toLowerCase());

    const matchesTags = activeTags.length === 0
      || activeTags.every(tag => pub.tags?.includes(tag));

    return matchesKeywords && matchesTags;
  });

  const recommendedTags = Array.from(
    filteredPublications.reduce((acc, pub) => {
      for (const tag of pub.tags ?? []) {
        if (activeTags.includes(tag)) {
          continue;
        }
        acc.set(tag, (acc.get(tag) ?? 0) + 1);
      }
      return acc;
    }, new Map<string, number>())
  )
    .sort((a, b) => b[1] - a[1])
    .slice(0, 12)
    .map(([name, supportCount]) => ({ name, supportCount }));

  const pageStart = page * PAGE_SIZE;
  const pagedItems = filteredPublications.slice(pageStart, pageStart + PAGE_SIZE);
  const hasMoreItems = pageStart + PAGE_SIZE < filteredPublications.length;

  const toggleTag = (tag: string) => {
    setActiveTags(prev =>
      prev.includes(tag) ? prev.filter(t => t !== tag) : [...prev, tag]
    );
    setPage(0);
  };

  const handleSignOut = useCallback(() => {
    clearAuth();
    localStorage.removeItem("serviceToken");
    router.replace("/login");
  }, [clearAuth, router]);

  const beltColor = user?.belt ? BELT_COLOR[user.belt] : "#87948c";
  const initials = user
    ? `${user.firstName?.charAt(0) ?? ""}${user.lastName?.charAt(0) ?? ""}`.toUpperCase()
    : "?";

  if (!mounted || !user) return null;

  return (
    <div style={{ background: "#131315", minHeight: "100vh", color: "#e5e1e4" }}>
      {/* ── Top nav ─────────────────────────────────────── */}
      <header
        className="glass"
        style={{ position: "fixed", top: 0, width: "100%", zIndex: 50, borderBottom: "1px solid rgba(61,73,67,0.1)" }}
      >
        <div style={{ maxWidth: 1280, margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 1.5rem", height: 64 }}>
          <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 900, fontSize: "1.1rem", letterSpacing: "0.2em", color: "#e5e1e4" }}>
            SILENT DOJO
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            {/* Belt badge */}
            {user.belt && (
              <div style={{ display: "flex", alignItems: "center", gap: 6, background: "#2a2a2c", padding: "0.3rem 0.75rem", borderRadius: 4, border: "1px solid rgba(61,73,67,0.15)" }}>
                <span style={{ width: 8, height: 8, borderRadius: "50%", background: beltColor, display: "inline-block", border: user.belt === "BLACK" ? "1px solid #3d4943" : undefined }} />
                <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em" }}>
                  {user.belt} Belt
                </span>
              </div>
            )}
            <Link href="/rag" style={{ display: "flex", alignItems: "center", gap: 5, background: "#201f21", color: "#68dbae", padding: "0.4rem 0.75rem", borderRadius: 4, textDecoration: "none", fontSize: "0.625rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em", border: "1px solid rgba(104,219,174,0.2)" }}>
              <span className="material-symbols-outlined" style={{ fontSize: 14 }}>forum</span>
              Tutor
            </Link>
            <Link href="/training-plan" style={{ display: "flex", alignItems: "center", gap: 5, background: "#1e1a2e", color: "#a78bfa", padding: "0.4rem 0.75rem", borderRadius: 4, textDecoration: "none", fontSize: "0.625rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em", border: "1px solid rgba(167,139,250,0.2)" }}>
              <span className="material-symbols-outlined" style={{ fontSize: 14 }}>fitness_center</span>
              Plan
            </Link>
            {/* Upload shortcut */}
            <Link href="/studio" style={{ display: "flex", alignItems: "center", gap: 4, background: "#26a37a", color: "#003121", padding: "0.4rem 0.75rem", borderRadius: 4, textDecoration: "none", fontSize: "0.625rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em" }}>
              <span className="material-symbols-outlined" style={{ fontSize: 14 }}>add_circle</span>
              New
            </Link>
            {/* Avatar / profile */}
            <Link href="/profile" style={{ width: 36, height: 36, borderRadius: "50%", background: "#353437", display: "flex", alignItems: "center", justifyContent: "center", border: "2px solid rgba(104,219,174,0.3)", fontSize: "0.75rem", fontWeight: 700, color: "#68dbae", textDecoration: "none" }}>
              {initials}
            </Link>
          </div>
        </div>
      </header>

      {/* ── Main ────────────────────────────────────────── */}
      <main style={{ maxWidth: 1280, margin: "0 auto", padding: "6rem 1.5rem 6rem", minHeight: "100vh" }}>

        {/* Hero / Upload CTA */}
        <section style={{ marginBottom: "3rem" }}>
          <div
            style={{ position: "relative", background: "#1b1b1d", borderRadius: 8, border: "2px solid rgba(104,219,174,0.15)", overflow: "hidden", cursor: "pointer", transition: "border-color 0.4s" }}
            onMouseEnter={e => (e.currentTarget.style.borderColor = "rgba(104,219,174,0.5)")}
            onMouseLeave={e => (e.currentTarget.style.borderColor = "rgba(104,219,174,0.15)")}
            onClick={() => router.push("/studio")}
          >
            {/* BG image */}
            <div style={{ position: "absolute", inset: 0, backgroundImage: "url(https://images.unsplash.com/photo-1555597673-b21d5c935865?q=80&w=2000&auto=format&fit=crop)", backgroundSize: "cover", backgroundPosition: "center", opacity: 0.07 }} />
            <div style={{ position: "relative", padding: "2.5rem 3rem", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
              <span style={{ fontSize: "0.6875rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.2em", color: "#68dbae" }}>
                AI Engine v2.4
              </span>
              <h1 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "clamp(2rem, 5vw, 3.5rem)", lineHeight: 1, textTransform: "uppercase", color: "#e5e1e4" }}>
                UPLOAD &amp; ANALYZE
              </h1>
              <p style={{ color: "#bccac1", fontSize: "1rem", maxWidth: 480, lineHeight: 1.6 }}>
                Record your rolls. Our computer vision identifies positional errors and missed submission opportunities in seconds.
              </p>
              <div style={{ display: "flex", gap: 12, marginTop: "0.5rem" }}>
                <button
                  onClick={e => { e.stopPropagation(); router.push("/studio"); }}
                  style={{ display: "flex", alignItems: "center", gap: 8, background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.15em", padding: "0.75rem 1.5rem", border: "none", borderRadius: 4, cursor: "pointer", transition: "background 0.2s" }}
                >
                  <span className="material-symbols-outlined" style={{ fontSize: 16 }}>upload_file</span>
                  Start Analysis
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Feed header + search */}
        <div style={{ marginBottom: "2rem", display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1.25rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>
              {user.firstName ? `${user.firstName}'s Library` : "My Library"}
            </h2>
            <button onClick={handleSignOut} style={{ display: "flex", alignItems: "center", gap: 4, background: "none", border: "none", color: "#87948c", cursor: "pointer", fontSize: "0.75rem", fontFamily: "'Manrope', sans-serif" }}>
              <span className="material-symbols-outlined" style={{ fontSize: 16 }}>logout</span>
              Sign out
            </button>
          </div>

          {/* Search bar */}
          <div style={{ position: "relative" }}>
            <span className="material-symbols-outlined" style={{ position: "absolute", left: 14, top: "50%", transform: "translateY(-50%)", color: "#87948c", fontSize: 18, pointerEvents: "none" }}>search</span>
            <input
              type="text"
              value={search}
              onChange={e => { setSearch(e.target.value); setPage(0); }}
              placeholder="Search techniques, sessions..."
              style={{ width: "100%", background: "#131315", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem 0.85rem 2.75rem", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.875rem", outline: "none" }}
              onFocus={e => (e.currentTarget.style.borderColor = "rgba(104,219,174,0.4)")}
              onBlur={e => (e.currentTarget.style.borderColor = "#2a2a2f")}
            />
          </div>

          {/* Tag filters — dynamic from recommended-tags API */}
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, paddingBottom: 4 }}>
            <button
              onClick={() => { setActiveTags([]); setPage(0); }}
              style={{ whiteSpace: "nowrap", padding: "0.4rem 1rem", borderRadius: 999, fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", cursor: "pointer", background: activeTags.length === 0 ? "#68dbae" : "transparent", color: activeTags.length === 0 ? "#003121" : "#87948c", border: activeTags.length === 0 ? "none" : "1px solid rgba(61,73,67,0.6)", transition: "all 0.2s" }}
            >
              All
            </button>
            {/* Active tags always visible (even if not in current recommendations) */}
            {activeTags.map(tag => (
              <button
                key={`active-${tag}`}
                onClick={() => toggleTag(tag)}
                style={{ whiteSpace: "nowrap", padding: "0.4rem 1rem", borderRadius: 999, fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", cursor: "pointer", background: "rgba(104,219,174,0.15)", color: "#68dbae", border: "1px solid rgba(104,219,174,0.3)", transition: "all 0.2s" }}
              >
                {tag.replace(/_/g, " ")} ×
              </button>
            ))}
            {/* Recommended tags (excluding already-active ones) */}
            {recommendedTags
              .filter(r => !activeTags.includes(r.name))
              .map(r => (
                <button
                  key={r.name}
                  onClick={() => toggleTag(r.name)}
                  style={{ whiteSpace: "nowrap", padding: "0.4rem 1rem", borderRadius: 999, fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", cursor: "pointer", background: "transparent", color: "#87948c", border: "1px solid rgba(61,73,67,0.4)", transition: "all 0.2s" }}
                >
                  {r.name.replace(/_/g, " ")}
                </button>
              ))}
          </div>
        </div>

        {/* Grid */}
        {isLoading ? (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: "1.5rem" }}>
            {Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} />)}
          </div>
        ) : !pagedItems.length ? (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: 320, gap: 16, color: "#87948c" }}>
            <span className="material-symbols-outlined" style={{ fontSize: 64, color: "#353437" }}>video_library</span>
            <p style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1.1rem", textTransform: "uppercase", letterSpacing: "0.05em", color: "#353437" }}>
              No sessions yet
            </p>
            <p style={{ fontSize: "0.875rem", color: "#47464c" }}>Upload your first training session to get AI feedback.</p>
            <button onClick={() => router.push("/studio")} style={{ background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.15em", padding: "0.75rem 1.5rem", border: "none", borderRadius: 4, cursor: "pointer" }}>
              Upload Now
            </button>
          </div>
        ) : (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: "1.5rem", opacity: isFetching ? 0.6 : 1, transition: "opacity 0.2s" }}>
              {pagedItems.map(pub => <PublicationCard key={pub.id} pub={pub} />)}
            </div>
            {/* Pagination */}
            {(page > 0 || hasMoreItems) && (
              <div style={{ display: "flex", justifyContent: "center", gap: 12, marginTop: "2.5rem" }}>
                {page > 0 && (
                  <button onClick={() => setPage(p => p - 1)} style={{ padding: "0.6rem 1.2rem", background: "#201f21", color: "#e5e1e4", border: "1px solid rgba(61,73,67,0.4)", borderRadius: 4, cursor: "pointer", fontFamily: "'Manrope', sans-serif", fontSize: "0.75rem", fontWeight: 700 }}>
                    ← Previous
                  </button>
                )}
                {hasMoreItems && (
                  <button onClick={() => setPage(p => p + 1)} style={{ padding: "0.6rem 1.2rem", background: "#201f21", color: "#68dbae", border: "1px solid rgba(104,219,174,0.3)", borderRadius: 4, cursor: "pointer", fontFamily: "'Manrope', sans-serif", fontSize: "0.75rem", fontWeight: 700 }}>
                    Load more →
                  </button>
                )}
              </div>
            )}
          </>
        )}
      </main>

      {/* ── Bottom nav (mobile) ─────────────────────────── */}
      <nav style={{ position: "fixed", bottom: 0, width: "100%", zIndex: 50, background: "#131315", borderTop: "1px solid rgba(57,57,59,0.15)", display: "flex", justifyContent: "space-around", alignItems: "center", paddingTop: 8, paddingBottom: 24 }}>
        {[
          { icon: "grid_view",     label: "Feed",    href: "/" },
          { icon: "forum",         label: "Tutor",   href: "/rag" },
          { icon: "fitness_center",label: "Plan",    href: "/training-plan" },
          { icon: "add_circle",    label: "Upload",  href: "/studio", fill: true, accent: true },
          { icon: "person",        label: "Profile", href: "/profile" },
        ].map(item => {
          const isUpload = item.accent;
          return (
            <Link key={item.label} href={item.href} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 2, textDecoration: "none", color: isUpload ? "#68dbae" : "#39393b" }}>
              <span className={`material-symbols-outlined${item.fill ? " icon-filled" : ""}`} style={{ fontSize: 24 }}>{item.icon}</span>
              <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.05em" }}>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
        @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }
      `}</style>
    </div>
  );
}
