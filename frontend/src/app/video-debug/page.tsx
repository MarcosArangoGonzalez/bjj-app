"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { debugVideo } from "@/lib/ragService";
import type { VideoDebugResponse } from "@/lib/types";
import { useAuthStore } from "@/store/authStore";

function VideoDebugContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const user = useAuthStore((state) => state.user);
  const clearAuth = useAuthStore((state) => state.clearAuth);

  const [publicationId, setPublicationId] = useState(searchParams.get("pub") ?? "");
  const [query, setQuery] = useState("");
  const [focusTechnique, setFocusTechnique] = useState("");
  const [strictGrounding, setStrictGrounding] = useState(true);
  const [result, setResult] = useState<VideoDebugResponse | null>(null);

  useEffect(() => {
    if (!user) router.replace("/login");
  }, [user, router]);

  const beltColor = useMemo(() => {
    switch (user?.belt) {
      case "BLACK": return "#171717";
      case "BROWN": return "#7b4b2a";
      case "PURPLE": return "#6b3db9";
      case "BLUE": return "#1f5fe0";
      default: return "#f3f4f6";
    }
  }, [user?.belt]);

  const mutation = useMutation({
    mutationFn: () =>
      debugVideo({
        publication_id: Number(publicationId),
        query: query.trim() || undefined,
        focus_technique: focusTechnique.trim() || undefined,
        strict_grounding: strictGrounding,
        include_reference_sources: true,
      }),
    onSuccess: (data) => setResult(data),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!publicationId.trim() || mutation.isPending) return;
    mutation.mutate();
  };

  const handleSignOut = () => {
    clearAuth();
    localStorage.removeItem("serviceToken");
    router.replace("/login");
  };

  const formatMs = (ms: number) => {
    const total = Math.round(ms / 1000);
    const m = Math.floor(total / 60);
    const s = total % 60;
    return m > 0 ? `${m}:${String(s).padStart(2, "0")}` : `${s}s`;
  };

  if (!user) return null;

  return (
    <div style={{ minHeight: "100vh", background: "#131315", color: "#e5e1e4" }}>
      <header
        className="glass"
        style={{ position: "fixed", top: 0, width: "100%", zIndex: 40, borderBottom: "1px solid rgba(61,73,67,0.1)" }}
      >
        <div style={{ maxWidth: 1120, margin: "0 auto", height: 64, padding: "0 1.5rem", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Link href="/" style={{ color: "#e5e1e4", textDecoration: "none", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 900, letterSpacing: "0.18em" }}>
              SILENT DOJO
            </Link>
            <span style={{ fontSize: "0.625rem", fontWeight: 800, letterSpacing: "0.14em", textTransform: "uppercase", color: "#fb923c" }}>
              Video Debug
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Link href="/rag" style={{ fontSize: "0.75rem", color: "#87948c", textDecoration: "none" }}>RAG Tutor</Link>
            <Link href="/training-plan" style={{ fontSize: "0.75rem", color: "#87948c", textDecoration: "none" }}>Training Plan</Link>
            <div style={{ display: "flex", alignItems: "center", gap: 6, background: "#2a2a2c", padding: "0.3rem 0.75rem", borderRadius: 4, border: "1px solid rgba(61,73,67,0.15)" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: beltColor, display: "inline-block" }} />
              <span style={{ fontSize: "0.5625rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.12em" }}>
                {user.belt ?? "WHITE"} Belt
              </span>
            </div>
            <button onClick={handleSignOut} style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", fontSize: "0.75rem" }}>
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main style={{ maxWidth: 1120, margin: "0 auto", padding: "6rem 1.5rem 3rem" }}>
        <section style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.5fr) minmax(280px, 1fr)", gap: "1.5rem", alignItems: "start" }}>

          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(251,146,60,0.15)", padding: "1.5rem" }}>
              <div style={{ marginBottom: "1.25rem" }}>
                <span style={{ fontSize: "0.6875rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.16em", color: "#fb923c" }}>
                  Technical Analyst
                </span>
                <h1 style={{ margin: "0.25rem 0 0.5rem", fontFamily: "'Space Grotesk', sans-serif", fontSize: "clamp(1.8rem, 4vw, 2.8rem)", lineHeight: 1, textTransform: "uppercase" }}>
                  Video Debugger
                </h1>
                <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.6 }}>
                  Provide a video ID to get timeline-specific technical corrections compared against reference BJJ material.
                </p>
              </div>

              <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
                <div>
                  <label style={{ display: "block", fontSize: "0.75rem", fontWeight: 700, color: "#fb923c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                    Publication ID *
                  </label>
                  <input
                    value={publicationId}
                    onChange={(e) => setPublicationId(e.target.value)}
                    placeholder="e.g. 42"
                    style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.95rem", outline: "none" }}
                  />
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "0.75rem" }}>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Query (optional)
                    </label>
                    <input
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="e.g. Fix my armbar mechanics"
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    />
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Focus Technique (optional)
                    </label>
                    <input
                      value={focusTechnique}
                      onChange={(e) => setFocusTechnique(e.target.value)}
                      placeholder="e.g. armbar, triangle"
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    />
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={strictGrounding}
                      onChange={(e) => setStrictGrounding(e.target.checked)}
                      style={{ width: 16, height: 16, accentColor: "#fb923c" }}
                    />
                    <span style={{ fontSize: "0.8125rem", color: "#bccac1" }}>Strict grounding (only cite video evidence)</span>
                  </label>
                </div>

                <button
                  type="submit"
                  disabled={mutation.isPending || !publicationId.trim()}
                  style={{ alignSelf: "flex-start", background: mutation.isPending ? "#3d2310" : "#c2410c", color: "#fff7ed", border: "none", borderRadius: 4, padding: "0.8rem 1.5rem", cursor: mutation.isPending ? "wait" : "pointer", fontWeight: 800, fontFamily: "'Space Grotesk', sans-serif", fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.14em" }}
                >
                  {mutation.isPending ? "Analyzing..." : "Debug Video"}
                </button>
              </form>
            </div>

            {mutation.isError && (
              <div style={{ background: "#1e1215", border: "1px solid rgba(220,38,38,0.25)", borderRadius: 8, padding: "1.25rem" }}>
                <p style={{ margin: 0, color: "#fca5a5" }}>Request failed. Check that the backend and ai-service are running and the publication ID exists.</p>
              </div>
            )}

            {result && (
              <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(251,146,60,0.15)", padding: "1.5rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.75rem" }}>
                    <h2 style={{ margin: 0, fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fb923c" }}>
                      Analysis Summary
                    </h2>
                    <div style={{ display: "flex", gap: 6 }}>
                      {result.confidence != null && (
                        <span style={{ fontSize: "0.5625rem", fontWeight: 700, color: result.confidence >= 0.7 ? "#68dbae" : "#fbbf24", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                          {Math.round(result.confidence * 100)}% conf
                        </span>
                      )}
                      <span style={{ fontSize: "0.5625rem", fontWeight: 700, color: "#87948c", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                        {result.timeline_feedback.length} events
                      </span>
                    </div>
                  </div>
                  <p style={{ margin: 0, color: "#e5e1e4", lineHeight: 1.7 }}>{result.summary}</p>

                  {result.warnings?.length > 0 && (
                    <div style={{ marginTop: "0.75rem", display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {result.warnings.map((w) => (
                        <span key={w} style={{ fontSize: "0.5625rem", fontWeight: 700, color: "#fbbf24", background: "rgba(251,191,36,0.08)", border: "1px solid rgba(251,191,36,0.25)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                          ⚠ {w}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                {result.timeline_feedback.length > 0 && (
                  <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(61,73,67,0.14)", padding: "1.5rem" }}>
                    <h2 style={{ margin: "0 0 1rem", fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fb923c" }}>
                      Timeline Feedback
                    </h2>
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                      {result.timeline_feedback.map((item, i) => (
                        <div key={i} style={{ background: "#111214", borderRadius: 6, padding: "1rem", borderLeft: "3px solid rgba(251,146,60,0.5)" }}>
                          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: "0.5rem" }}>
                            <span style={{ fontSize: "0.6875rem", fontWeight: 800, color: "#fb923c", background: "rgba(251,146,60,0.1)", border: "1px solid rgba(251,146,60,0.25)", borderRadius: 4, padding: "0.15rem 0.5rem", whiteSpace: "nowrap" }}>
                              {formatMs(item.timestamp_start_ms)} – {formatMs(item.timestamp_end_ms)}
                            </span>
                            <span style={{ fontSize: "0.8125rem", fontWeight: 700, color: "#e5e1e4" }}>{item.issue}</span>
                          </div>
                          <div style={{ fontSize: "0.8125rem", color: "#87948c", marginBottom: "0.4rem" }}>
                            <strong style={{ color: "#bccac1" }}>Observed:</strong> {item.observed}
                          </div>
                          <div style={{ fontSize: "0.8125rem", color: "#87948c", marginBottom: "0.4rem" }}>
                            <strong style={{ color: "#68dbae" }}>Correction:</strong> {item.correction}
                          </div>
                          <div style={{ fontSize: "0.75rem", color: "#87948c", fontStyle: "italic" }}>
                            {item.why_it_matters}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                  {result.top_corrections?.length > 0 && (
                    <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(220,38,38,0.15)", padding: "1.25rem" }}>
                      <h3 style={{ margin: "0 0 0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fca5a5" }}>
                        Top Corrections
                      </h3>
                      <ol style={{ margin: 0, paddingLeft: "1.25rem", display: "flex", flexDirection: "column", gap: 8 }}>
                        {result.top_corrections.map((c, i) => (
                          <li key={i} style={{ fontSize: "0.875rem", color: "#d1d5db", lineHeight: 1.6 }}>{c}</li>
                        ))}
                      </ol>
                    </div>
                  )}

                  {result.follow_up_drills?.length > 0 && (
                    <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(104,219,174,0.15)", padding: "1.25rem" }}>
                      <h3 style={{ margin: "0 0 0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#68dbae" }}>
                        Follow-up Drills
                      </h3>
                      <ul style={{ margin: 0, paddingLeft: "1.25rem", display: "flex", flexDirection: "column", gap: 8 }}>
                        {result.follow_up_drills.map((d, i) => (
                          <li key={i} style={{ fontSize: "0.875rem", color: "#d1d5db", lineHeight: 1.6 }}>{d}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          <aside style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fb923c" }}>
                How it works
              </h3>
              <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.7, fontSize: "0.875rem" }}>
                The analyst separates what is <strong style={{ color: "#e5e1e4" }}>observed</strong> in the video from what is <strong style={{ color: "#68dbae" }}>recommended</strong> by reference material. Each correction is anchored to a timestamp and cited against reference BJJ sources.
              </p>
            </div>

            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fb923c" }}>
                Tip
              </h3>
              <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.7, fontSize: "0.875rem" }}>
                You can link here directly from an analysis page using <code style={{ color: "#fb923c", fontSize: "0.75rem" }}>?pub=&lt;id&gt;</code> to pre-fill the publication ID.
              </p>
            </div>

            {result?.sources && result.sources.length > 0 && (
              <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
                <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fb923c" }}>
                  Sources ({result.sources.length})
                </h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {result.sources.map((source, i) => (
                    <Link
                      key={source.knowledge_unit_id ?? `src-${i}`}
                      href={source.publication_id ? `/analysis/${source.publication_id}` : "#"}
                      style={{ background: source.is_primary_evidence ? "#111820" : "#111214", border: `1px solid ${source.is_primary_evidence ? "rgba(251,146,60,0.2)" : "rgba(61,73,67,0.16)"}`, borderRadius: 6, padding: "0.75rem", textDecoration: "none", display: "block" }}
                    >
                      <div style={{ fontSize: "0.75rem", fontWeight: 700, color: "#e5e1e4" }}>
                        {source.title ?? "Untitled"}
                      </div>
                      <div style={{ marginTop: 3, fontSize: "0.6875rem", color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em" }}>
                        {source.unit_type ?? "doc"}
                        {source.relevance_score != null ? ` · ${Math.round(source.relevance_score * 100)}%` : ""}
                        {source.timestamp_start_ms != null ? ` · @${formatMs(source.timestamp_start_ms)}` : ""}
                        {source.technique ? ` · ${source.technique}` : ""}
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </aside>
        </section>
      </main>
    </div>
  );
}

export default function VideoDebugPage() {
  return (
    <Suspense>
      <VideoDebugContent />
    </Suspense>
  );
}
