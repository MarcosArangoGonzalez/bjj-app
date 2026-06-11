"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { generateTrainingPlan } from "@/lib/ragService";
import type { TrainingPlanResponse } from "@/lib/types";
import { useAuthStore } from "@/store/authStore";

export default function TrainingPlanPage() {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const clearAuth = useAuthStore((state) => state.clearAuth);

  const [goal, setGoal] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("intermediate");
  const [giNoGi, setGiNoGi] = useState("gi");
  const [daysPerWeek, setDaysPerWeek] = useState(3);
  const [minutesPerSession, setMinutesPerSession] = useState(90);
  const [horizonWeeks, setHorizonWeeks] = useState(8);
  const [result, setResult] = useState<TrainingPlanResponse | null>(null);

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
      generateTrainingPlan({
        goal,
        experience_level: experienceLevel,
        gi_no_gi: giNoGi,
        days_per_week: daysPerWeek,
        minutes_per_session: minutesPerSession,
        horizon_weeks: horizonWeeks,
      }),
    onSuccess: (data) => setResult(data),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!goal.trim() || mutation.isPending) return;
    mutation.mutate();
  };

  const handleSignOut = () => {
    clearAuth();
    localStorage.removeItem("serviceToken");
    router.replace("/login");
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
            <span style={{ fontSize: "0.625rem", fontWeight: 800, letterSpacing: "0.14em", textTransform: "uppercase", color: "#a78bfa" }}>
              Training Plan
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <Link href="/rag" style={{ fontSize: "0.75rem", color: "#87948c", textDecoration: "none" }}>RAG Tutor</Link>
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
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(167,139,250,0.15)", padding: "1.5rem" }}>
              <div style={{ marginBottom: "1.25rem" }}>
                <span style={{ fontSize: "0.6875rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.16em", color: "#a78bfa" }}>
                  AI Coach
                </span>
                <h1 style={{ margin: "0.25rem 0 0.5rem", fontFamily: "'Space Grotesk', sans-serif", fontSize: "clamp(1.8rem, 4vw, 2.8rem)", lineHeight: 1, textTransform: "uppercase" }}>
                  Training Plan Generator
                </h1>
                <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.6 }}>
                  Describe your goal and the AI coach will build a structured periodized plan backed by the video library.
                </p>
              </div>

              <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
                <div>
                  <label style={{ display: "block", fontSize: "0.75rem", fontWeight: 700, color: "#a78bfa", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                    Goal *
                  </label>
                  <textarea
                    value={goal}
                    onChange={(e) => setGoal(e.target.value)}
                    placeholder="e.g. Improve back control and rear naked choke finishes for competition in 8 weeks"
                    rows={3}
                    style={{ width: "100%", resize: "vertical", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.95rem", lineHeight: 1.5, outline: "none" }}
                  />
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "0.75rem" }}>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Experience
                    </label>
                    <select
                      value={experienceLevel}
                      onChange={(e) => setExperienceLevel(e.target.value)}
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                    </select>
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Gi / No-Gi
                    </label>
                    <select
                      value={giNoGi}
                      onChange={(e) => setGiNoGi(e.target.value)}
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    >
                      <option value="gi">Gi</option>
                      <option value="nogi">No-Gi</option>
                      <option value="both">Both</option>
                    </select>
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Weeks
                    </label>
                    <select
                      value={horizonWeeks}
                      onChange={(e) => setHorizonWeeks(Number(e.target.value))}
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    >
                      {[4, 6, 8, 12, 16].map((w) => (
                        <option key={w} value={w}>{w} weeks</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "0.75rem" }}>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Days / week
                    </label>
                    <input
                      type="number"
                      value={daysPerWeek}
                      min={1}
                      max={7}
                      onChange={(e) => setDaysPerWeek(Number(e.target.value))}
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    />
                  </div>
                  <div>
                    <label style={{ display: "block", fontSize: "0.6875rem", fontWeight: 700, color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 6 }}>
                      Minutes / session
                    </label>
                    <input
                      type="number"
                      value={minutesPerSession}
                      min={30}
                      max={180}
                      step={15}
                      onChange={(e) => setMinutesPerSession(Number(e.target.value))}
                      style={{ width: "100%", background: "#111214", color: "#e5e1e4", border: "1px solid #2a2a2f", borderRadius: 8, padding: "0.85rem 1rem", fontSize: "0.875rem", outline: "none" }}
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={mutation.isPending || !goal.trim()}
                  style={{ alignSelf: "flex-start", background: mutation.isPending ? "#3d3060" : "#7c3aed", color: "#f5f3ff", border: "none", borderRadius: 4, padding: "0.8rem 1.5rem", cursor: mutation.isPending ? "wait" : "pointer", fontWeight: 800, fontFamily: "'Space Grotesk', sans-serif", fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.14em" }}
                >
                  {mutation.isPending ? "Generating..." : "Generate Plan"}
                </button>
              </form>
            </div>

            {mutation.isError && (
              <div style={{ background: "#1e1215", border: "1px solid rgba(220,38,38,0.25)", borderRadius: 8, padding: "1.25rem" }}>
                <p style={{ margin: 0, color: "#fca5a5" }}>Request failed. Check that the backend and ai-service are running.</p>
              </div>
            )}

            {result && (
              <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <div style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(167,139,250,0.15)", padding: "1.5rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.75rem" }}>
                    <h2 style={{ margin: 0, fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#a78bfa" }}>
                      Plan Summary
                    </h2>
                    <div style={{ display: "flex", gap: 6 }}>
                      {result.confidence != null && (
                        <span style={{ fontSize: "0.5625rem", fontWeight: 700, color: result.confidence >= 0.7 ? "#68dbae" : "#fbbf24", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                          {Math.round(result.confidence * 100)}% conf
                        </span>
                      )}
                      <span style={{ fontSize: "0.5625rem", fontWeight: 700, color: "#87948c", background: "#1e1e22", border: "1px solid rgba(61,73,67,0.3)", borderRadius: 4, padding: "0.15rem 0.5rem" }}>
                        {result.plan_horizon_weeks}w · {result.sessions.length} sessions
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

                {result.sessions.map((session) => (
                  <div
                    key={`w${session.week}-s${session.session}`}
                    style={{ background: "#17181b", borderRadius: 8, border: "1px solid rgba(61,73,67,0.14)", padding: "1.25rem" }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: "0.75rem" }}>
                      <span style={{ fontSize: "0.5625rem", fontWeight: 800, color: "#a78bfa", background: "rgba(167,139,250,0.1)", border: "1px solid rgba(167,139,250,0.25)", borderRadius: 4, padding: "0.15rem 0.5rem", textTransform: "uppercase", letterSpacing: "0.1em" }}>
                        Week {session.week} · Session {session.session}
                      </span>
                      <span style={{ fontSize: "0.8rem", fontWeight: 700, color: "#e5e1e4" }}>{session.objective}</span>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      {session.blocks.map((block, bi) => (
                        <div key={bi} style={{ background: "#111214", borderRadius: 6, padding: "0.75rem 1rem", display: "flex", alignItems: "flex-start", gap: 12 }}>
                          <span style={{ fontSize: "0.6875rem", fontWeight: 800, color: "#68dbae", whiteSpace: "nowrap", minWidth: 48 }}>
                            {block.minutes}min
                          </span>
                          <div>
                            <div style={{ fontSize: "0.8125rem", fontWeight: 700, color: "#e5e1e4" }}>{block.name}</div>
                            <div style={{ marginTop: 2, fontSize: "0.75rem", color: "#87948c", lineHeight: 1.5 }}>{block.details}</div>
                          </div>
                        </div>
                      ))}
                    </div>

                    {session.tips.length > 0 && (
                      <div style={{ marginTop: "0.75rem", display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {session.tips.map((tip, ti) => (
                          <span key={ti} style={{ fontSize: "0.75rem", color: "#bccac1", background: "#1e1e22", borderRadius: 6, padding: "0.3rem 0.65rem" }}>
                            {tip}
                          </span>
                        ))}
                      </div>
                    )}

                    {session.progress_check && (
                      <p style={{ margin: "0.75rem 0 0", fontSize: "0.75rem", color: "#a78bfa", fontStyle: "italic" }}>
                        ✓ {session.progress_check}
                      </p>
                    )}
                  </div>
                ))}

                {result.risks_or_gaps?.length > 0 && (
                  <div style={{ background: "#161719", borderRadius: 8, border: "1px solid rgba(251,191,36,0.18)", padding: "1.25rem" }}>
                    <h3 style={{ margin: "0 0 0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#fbbf24" }}>
                      Risks & Gaps
                    </h3>
                    <ul style={{ margin: 0, paddingLeft: "1.25rem", display: "flex", flexDirection: "column", gap: 6 }}>
                      {result.risks_or_gaps.map((r, i) => (
                        <li key={i} style={{ fontSize: "0.875rem", color: "#d1d5db", lineHeight: 1.6 }}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>

          <aside style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#a78bfa" }}>
                Goal Examples
              </h3>
              {[
                "Compete at white belt level in 8 weeks, focus on guard retention and armbar",
                "Improve back takes and rear naked choke finishing for blue belt competition",
                "Build a complete leg lock system from heel hook entries, 12 weeks no-gi",
              ].map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setGoal(example)}
                  style={{ width: "100%", textAlign: "left", background: "#111214", border: "1px solid rgba(61,73,67,0.16)", color: "#e5e1e4", borderRadius: 6, padding: "0.9rem 1rem", cursor: "pointer", marginBottom: 10, fontSize: "0.8rem", lineHeight: 1.5 }}
                >
                  {example}
                </button>
              ))}
            </div>

            <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
              <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#a78bfa" }}>
                How it works
              </h3>
              <p style={{ margin: 0, color: "#bccac1", lineHeight: 1.7, fontSize: "0.875rem" }}>
                The AI coach retrieves relevant techniques from the video library and builds a periodized plan grounded in actual recorded content. Sources are cited so you can trace each session block back to a video.
              </p>
            </div>

            {result?.sources && result.sources.length > 0 && (
              <div style={{ background: "#1b1b1d", borderRadius: 8, border: "1px solid rgba(61,73,67,0.15)", padding: "1.25rem" }}>
                <h3 style={{ marginTop: 0, marginBottom: "0.75rem", fontSize: "0.8rem", textTransform: "uppercase", letterSpacing: "0.12em", color: "#a78bfa" }}>
                  Sources ({result.sources.length})
                </h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {result.sources.map((source, i) => (
                    <Link
                      key={source.knowledge_unit_id ?? `src-${i}`}
                      href={source.publication_id ? `/analysis/${source.publication_id}` : "#"}
                      style={{ background: "#111214", border: "1px solid rgba(61,73,67,0.16)", borderRadius: 6, padding: "0.75rem", textDecoration: "none", display: "block" }}
                    >
                      <div style={{ fontSize: "0.75rem", fontWeight: 700, color: "#e5e1e4" }}>
                        {source.title ?? "Untitled"}
                      </div>
                      <div style={{ marginTop: 3, fontSize: "0.6875rem", color: "#87948c", textTransform: "uppercase", letterSpacing: "0.1em" }}>
                        {source.unit_type ?? "doc"}
                        {source.relevance_score != null ? ` · ${Math.round(source.relevance_score * 100)}%` : ""}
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
