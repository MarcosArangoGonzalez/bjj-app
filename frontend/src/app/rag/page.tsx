"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { queryRag } from "@/lib/ragService";
import type { RagQueryFilters, RagQueryResponse } from "@/lib/types";
import { useAuthStore } from "@/store/authStore";

const initialFilters: RagQueryFilters = {
  category: "",
  technique: "",
};

export default function RagPage() {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const clearAuth = useAuthStore((state) => state.clearAuth);
  const [query, setQuery] = useState("como paso de mount a triangle");
  const [filters, setFilters] = useState<RagQueryFilters>(initialFilters);
  const [history, setHistory] = useState<Array<{ question: string; response: RagQueryResponse }>>([]);
  const [sessionSummary, setSessionSummary] = useState<string | null>(null);

  useEffect(() => {
    if (!user) {
      router.replace("/login");
    }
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

  const ragMutation = useMutation({
    mutationFn: () =>
      queryRag({
        query,
        filters: {
          category: filters.category?.trim() || undefined,
          technique: filters.technique?.trim() || undefined,
        },
        session_summary: sessionSummary ?? undefined,
      }),
    onSuccess: (response) => {
      setHistory((current) => [{ question: query, response }, ...current]);
      if (response.session_summary) {
        setSessionSummary(response.session_summary);
      }
    },
  });

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!query.trim() || ragMutation.isPending) {
      return;
    }
    ragMutation.mutate();
  };

  const handleSignOut = () => {
    clearAuth();
    localStorage.removeItem("serviceToken");
    router.replace("/login");
  };

  const applyPrompt = (nextQuery: string, nextFilters: RagQueryFilters = initialFilters) => {
    setQuery(nextQuery);
    setFilters({
      category: nextFilters.category ?? "",
      technique: nextFilters.technique ?? "",
    });
  };

  const handleClearHistory = () => {
    setHistory([]);
    setSessionSummary(null);
  };

  if (!user) {
    return null;
  }

  const latestEntry = history[0];
  const latestResponse = latestEntry?.response;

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
            <span style={{ fontSize: "0.625rem", fontWeight: 800, letterSpacing: "0.14em", textTransform: "uppercase", color: "#68dbae" }}>
              RAG Tutor
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Link href="/training-plan" style={{ fontSize: "0.75rem", color: "#a78bfa", textDecoration: "none" }}>Training Plan</Link>
            <Link href="/video-debug" style={{ fontSize: "0.75rem", color: "#fb923c", textDecoration: "none" }}>Video Debug</Link>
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
        <section style={{ display: "grid", gridTemplateColumns: "minmax(0, 2fr) minmax(280px, 1fr)", gap: "1.5rem", alignItems: "start" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(104,219,174,0.15)", padding: "1.5rem" }}>
              <div style={{ display: "flex", flexDirection: "column", gap: 10, marginBottom: "1rem" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span style={{ fontSize: "0.6875rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.16em", color: "#68dbae" }}>
                    {sessionSummary ? "Conversational RAG" : "RAG Tutor"}
                  </span>
                  {sessionSummary && (
                    <span style={{ fontSize: "0.5625rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#26a37a", background: "rgba(38,163,122,0.12)", border: "1px solid rgba(38,163,122,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                      Memory active
                    </span>
                  )}
                </div>
                <h1 style={{ margin: 0, fontFamily: "'Space Grotesk', sans-serif", fontSize: "clamp(1.8rem, 4vw, 3rem)", lineHeight: 1, textTransform: "uppercase" }}>
                  Ask The Video Library
                </h1>
                <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.6, maxWidth: 700 }}>
                  {sessionSummary
                    ? "Session memory is active — each question builds on the previous context."
                    : "Ask a question to start the session. Memory activates after the first answer."}
                </p>
              </div>

              <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
                <textarea
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="How do I transition from mount to triangle?"
                  rows={4}
                  style={{ width: "100%", resize: "vertical", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "1rem", fontSize: "0.95rem", lineHeight: 1.5, outline: "none" }}
                />
                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "0.75rem" }}>
                  <input
                    value={filters.category ?? ""}
                    onChange={(event) => setFilters((current) => ({ ...current, category: event.target.value }))}
                    placeholder="Filter category, e.g. TRANSITION"
                    style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                  />
                  <input
                    value={filters.technique ?? ""}
                    onChange={(event) => setFilters((current) => ({ ...current, technique: event.target.value }))}
                    placeholder="Filter technique, e.g. mount_to_triangle_setup"
                    style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                  />
                </div>
                <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                  <button
                    type="submit"
                    disabled={ragMutation.isPending || !query.trim()}
                    style={{ background: ragMutation.isPending ? "#33584b" : "#26a37a", color: "#003121", border: "none", borderRadius: 4, padding: "0.8rem 1.25rem", cursor: ragMutation.isPending ? "wait" : "pointer", fontWeight: 800, fontFamily: "'Space Grotesk', sans-serif", fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.14em" }}
                  >
                    {ragMutation.isPending ? "Querying..." : "Ask RAG"}
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPrompt("triangle choke desde guard")}
                    style={{ background: "transparent", color: "#87948c", border: "1px solid rgba(61,73,67,0.4)", borderRadius: 4, padding: "0.8rem 1rem", cursor: "pointer", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.12em" }}
                  >
                    General Example
                  </button>
                  <button
                    type="button"
                    onClick={handleClearHistory}
                    disabled={!history.length}
                    style={{ background: "transparent", color: history.length ? "#87948c" : "#47464c", border: "1px solid rgba(61,73,67,0.4)", borderRadius: 4, padding: "0.8rem 1rem", cursor: history.length ? "pointer" : "default", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.12em" }}
                  >
                    Clear History
                  </button>
                </div>
              </form>
            </div>

            <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(61,73,67,0.12)", padding: "1.5rem", minHeight: 280 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                <h2 style={{ margin: 0, fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#68dbae" }}>
                  Latest Answer
                </h2>
                {latestResponse && (
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    {latestResponse.mode && (
                      <span style={{ fontSize: "0.5625rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#87948c", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                        {latestResponse.mode}
                      </span>
                    )}
                    {latestResponse.confidence != null && (
                      <span style={{ fontSize: "0.5625rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: latestResponse.confidence >= 0.7 ? "#68dbae" : latestResponse.confidence >= 0.4 ? "#fbbf24" : "#fca5a5", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                        {Math.round(latestResponse.confidence * 100)}% conf
                      </span>
                    )}
                    <span style={{ fontSize: "0.6875rem", color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em" }}>
                      {latestResponse.sources.length} sources
                    </span>
                  </div>
                )}
              </div>

              {ragMutation.isError && (
                <p style={{ margin: 0, color: "#fca5a5", lineHeight: 1.6 }}>
                  The RAG request failed. Check that the backend and ai-service are both running and that you are logged in.
                </p>
              )}

              {!ragMutation.isError && latestResponse && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                  <p style={{ margin: 0, color: "#e5e1e4", lineHeight: 1.7, whiteSpace: "pre-wrap" }}>
                    {latestResponse.answer}
                  </p>
                  {latestResponse.warnings && latestResponse.warnings.length > 0 && (
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {latestResponse.warnings.map((w) => (
                        <span key={w} style={{ fontSize: "0.5625rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#fbbf24", background: "rgba(251,191,36,0.08)", border: "1px solid rgba(251,191,36,0.25)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                          ⚠ {w}
                        </span>
                      ))}
                    </div>
                  )}
                  {latestEntry && (
                    <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                      <button
                        type="button"
                        onClick={() => applyPrompt(latestEntry.question)}
                        style={{ background: "#111214", color: "#68dbae", border: "1px solid rgba(104,219,174,0.2)", borderRadius: 999, padding: "0.5rem 0.9rem", cursor: "pointer", fontSize: "0.6875rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em" }}
                      >
                        Reuse Query
                      </button>
                    </div>
                  )}
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {latestResponse.sources.map((source, index) => {
                      const ts = source.timestamp_start_ms != null
                        ? `${(source.timestamp_start_ms / 1000).toFixed(1)}s`
                        : null;
                      const score = source.relevance_score != null
                        ? `${Math.round(source.relevance_score * 100)}%`
                        : null;
                      return (
                        <Link
                          key={source.knowledge_unit_id ?? `src-${index}`}
                          href={source.publication_id ? `/analysis/${source.publication_id}` : "#"}
                          style={{ background: source.is_primary_evidence ? "#111820" : "#111214", border: `1px solid ${source.is_primary_evidence ? "rgba(104,219,174,0.25)" : "rgba(61,73,67,0.16)"}`, borderRadius: 6, padding: "0.85rem 1rem", textDecoration: "none", display: "block" }}
                        >
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                            <div style={{ fontSize: "0.75rem", fontWeight: 700, color: "#e5e1e4" }}>
                              {source.title ?? "Untitled source"}
                            </div>
                            {score && (
                              <span style={{ fontSize: "0.5625rem", fontWeight: 700, color: "#68dbae", background: "rgba(104,219,174,0.1)", border: "1px solid rgba(104,219,174,0.2)", borderRadius: 4, padding: "0.15rem 0.4rem", whiteSpace: "nowrap" }}>
                                {score}
                              </span>
                            )}
                          </div>
                          <div style={{ marginTop: 4, fontSize: "0.6875rem", color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em" }}>
                            {source.unit_type ?? source.segment_type ?? "doc"}
                            {ts ? ` · ${ts}` : ""}
                            {source.technique ? ` · ${source.technique}` : ""}
                          </div>
                          {source.visuals && source.visuals.length > 0 && (
                            <div style={{ marginTop: 6, display: "flex", gap: 4, flexWrap: "wrap" }}>
                              {source.visuals.slice(0, 3).map((v) => (
                                <span key={v} style={{ fontSize: "0.5625rem", color: "#bccac1", background: "#1e1e22", borderRadius: 4, padding: "0.1rem 0.4rem" }}>
                                  {v}
                                </span>
                              ))}
                            </div>
                          )}
                        </Link>
                      );
                    })}
                  </div>
                </div>
              )}

              {!ragMutation.isError && !latestResponse && (
                <p style={{ margin: 0, color: "#87948c", lineHeight: 1.6 }}>
                  Ask a question to test the current RAG endpoint. Tactical questions work best when you provide category or technique filters.
                </p>
              )}
            </div>
          </div>

          <aside style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#68dbae" }}>
                Suggested Queries
              </h3>
              {[
                {
                  label: "Mount to triangle",
                  query: "como paso de mount a triangle",
                  filters: { category: "TRANSITION", technique: "mount_to_triangle_setup" },
                },
                {
                  label: "Triangle from guard",
                  query: "triangle choke desde guard",
                  filters: initialFilters,
                },
                {
                  label: "Heel hook entries",
                  query: "how do I enter inside heel hook from leg entanglement",
                  filters: { category: "SUBMISSION", technique: "heel_hook" },
                },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => applyPrompt(preset.query, preset.filters)}
                  style={{ width: "100%", textAlign: "left", background: "#111214", border: "1px solid rgba(61,73,67,0.16)", color: "#e5e1e4", borderRadius: 6, padding: "0.9rem 1rem", cursor: "pointer", marginBottom: 10 }}
                >
                  <div style={{ fontSize: "0.8rem", fontWeight: 700 }}>{preset.label}</div>
                  <div style={{ marginTop: 4, fontSize: "0.7rem", color: "#87948c", lineHeight: 1.5 }}>{preset.query}</div>
                </button>
              ))}
            </div>

            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#68dbae" }}>
                Session History
              </h3>
              {!history.length ? (
                <p style={{ margin: 0, color: "#87948c", lineHeight: 1.6, fontSize: "0.875rem" }}>
                  Your recent stateless queries will appear here for quick reuse during this browser session.
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {history.map((entry, index) => (
                    <button
                      key={`${entry.question}-${index}`}
                      type="button"
                      onClick={() => applyPrompt(entry.question)}
                      style={{ width: "100%", textAlign: "left", background: index === 0 ? "#111214" : "#18191c", border: "1px solid rgba(61,73,67,0.16)", color: "#e5e1e4", borderRadius: 6, padding: "0.9rem 1rem", cursor: "pointer" }}
                    >
                      <div style={{ fontSize: "0.75rem", fontWeight: 700, marginBottom: 4 }}>
                        {entry.question}
                      </div>
                      <div style={{ fontSize: "0.6875rem", color: "#87948c", lineHeight: 1.5 }}>
                        {entry.response.answer.slice(0, 140)}
                        {entry.response.answer.length > 140 ? "..." : ""}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#68dbae" }}>
                Scope Today
              </h3>
              <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.7, fontSize: "0.875rem" }}>
                Conversational memory is active via <code style={{ color: "#68dbae", fontSize: "0.75rem" }}>session_summary</code>. Each answer updates the context forwarded to the next query. Clear history to reset the session.
              </p>
            </div>

            <div style={{ background: "#161719", borderRadius: 8, border: "1px solid rgba(220,38,38,0.18)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fca5a5" }}>
                Next Module
              </h3>
              <p style={{ margin: 0, color: "#d1d5db", lineHeight: 1.7, fontSize: "0.875rem" }}>
                Technical correction should be a separate capability from tutor RAG: detect the technique, extract biomechanical cues, compare against a reference pattern, and return specific corrections for the student.
              </p>
            </div>
          </aside>
        </section>
      </main>
    </div>
  );
}
