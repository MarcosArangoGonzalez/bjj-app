"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { updateProfile, changePassword } from "@/lib/userService";
import { getMyPublications } from "@/lib/publicationService";
import type { PublicationDto } from "@/lib/types";
import { useAuthStore } from "@/store/authStore";

const BELTS = ["WHITE", "BLUE", "PURPLE", "BROWN", "BLACK"] as const;

const BELT_COLOR: Record<string, string> = {
  WHITE:  "#e5e1e4",
  BLUE:   "#3b6fd4",
  PURPLE: "#7e3fa0",
  BROWN:  "#6b3f1f",
  BLACK:  "#1a1a1a",
};

type Tab = "profile" | "security" | "sessions";

const labelStyle: React.CSSProperties = {
  display: "block",
  fontSize: "0.625rem",
  fontFamily: "'Manrope', sans-serif",
  fontWeight: 700,
  textTransform: "uppercase",
  letterSpacing: "0.12em",
  color: "#87948c",
  marginBottom: 8,
};

const inputStyle: React.CSSProperties = {
  width: "100%",
  background: "#201f21",
  border: "none",
  color: "#e5e1e4",
  fontFamily: "'Manrope', sans-serif",
  fontSize: "0.9375rem",
  padding: "0.9rem 1rem",
  outline: "none",
  borderRadius: 2,
};

export default function ProfilePage() {
  const router = useRouter();
  const { user, serviceToken, setAuth, clearAuth } = useAuthStore();
  const [mounted, setMounted] = useState(false);
  const [tab, setTab] = useState<Tab>("profile");

  const [profileForm, setProfileForm] = useState({
    firstName: user?.firstName ?? "",
    lastName:  user?.lastName  ?? "",
    email:     user?.email     ?? "",
    belt:      (user?.belt     ?? "WHITE") as (typeof BELTS)[number],
  });

  const [pwForm, setPwForm] = useState({
    oldPassword: "", newPassword: "", confirmPassword: "",
  });
  const [profileMsg, setProfileMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [pwMsg, setPwMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => { if (mounted && !user) router.replace("/login"); }, [mounted, user, router]);

  const profileMutation = useMutation({
    mutationFn: () =>
      updateProfile(user!.id!, {
        firstName: profileForm.firstName,
        lastName:  profileForm.lastName,
        email:     profileForm.email,
        belt:      profileForm.belt,
      }),
    onSuccess: (updatedUser) => {
      setAuth(serviceToken!, { ...user!, ...updatedUser });
      setProfileMsg({ type: "ok", text: "Profile updated." });
    },
    onError: () => setProfileMsg({ type: "err", text: "Update failed." }),
  });

  const pwMutation = useMutation({
    mutationFn: () => {
      if (pwForm.newPassword !== pwForm.confirmPassword)
        throw new Error("Passwords don't match.");
      if (pwForm.newPassword.length < 6)
        throw new Error("New password must be at least 6 characters.");
      return changePassword(user!.id!, {
        oldPassword: pwForm.oldPassword,
        newPassword: pwForm.newPassword,
      });
    },
    onSuccess: () => {
      setPwMsg({ type: "ok", text: "Password changed." });
      setPwForm({ oldPassword: "", newPassword: "", confirmPassword: "" });
    },
    onError: (e: unknown) => {
      const msg = (e as { message?: string; response?: { data?: { message?: string } } })
        ?.response?.data?.message ?? (e as { message?: string })?.message ?? "Change failed.";
      setPwMsg({ type: "err", text: msg });
    },
  });

  const { data: sessions } = useQuery<PublicationDto[]>({
    queryKey: ["myPublications"],
    queryFn: getMyPublications,
    enabled: !!user && tab === "sessions",
    refetchInterval: (query) => {
      const pubs = query.state.data ?? [];
      return pubs.some(p => p.status === "PROCESSING") ? 5000 : false;
    },
  });

  const handleSignOut = () => {
    clearAuth();
    localStorage.removeItem("serviceToken");
    router.replace("/login");
  };

  if (!mounted || !user) return null;

  const initials = `${user.firstName?.charAt(0) ?? ""}${user.lastName?.charAt(0) ?? ""}`.toUpperCase() || "?";
  const beltColor = user.belt ? BELT_COLOR[user.belt] : "#87948c";

  return (
    <div style={{ background: "#131315", minHeight: "100vh", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif" }}>

      {/* ── Top bar ── */}
      <header style={{ position: "fixed", top: 0, width: "100%", zIndex: 50, display: "flex", alignItems: "center", gap: 12, padding: "0 1.5rem", height: 64, background: "rgba(19,19,21,0.85)", backdropFilter: "blur(12px)", borderBottom: "1px solid rgba(61,73,67,0.1)" }}>
        <button onClick={() => router.back()} style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", lineHeight: 1 }}>
          <span className="material-symbols-outlined">arrow_back</span>
        </button>
        <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.875rem", letterSpacing: "0.15em", textTransform: "uppercase" }}>
          Profile
        </span>
      </header>

      {/* ── Main ── */}
      <main style={{ maxWidth: 720, margin: "0 auto", padding: "5.5rem 1.5rem 4rem" }}>

        {/* Avatar + identity */}
        <div style={{ display: "flex", alignItems: "center", gap: "1.5rem", marginBottom: "2.5rem" }}>
          <div style={{ width: 72, height: 72, borderRadius: "50%", background: "#353437", display: "flex", alignItems: "center", justifyContent: "center", border: "2px solid rgba(104,219,174,0.35)", fontSize: "1.5rem", fontWeight: 900, color: "#68dbae", fontFamily: "'Space Grotesk', sans-serif", flexShrink: 0 }}>
            {initials}
          </div>
          <div>
            <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1.5rem", margin: 0, lineHeight: 1.2 }}>
              {user.firstName} {user.lastName}
            </h2>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8 }}>
              {user.belt && (
                <div style={{ display: "flex", alignItems: "center", gap: 5, background: "#2a2a2c", padding: "0.25rem 0.6rem", borderRadius: 999, border: "1px solid rgba(61,73,67,0.2)" }}>
                  <span style={{ width: 7, height: 7, borderRadius: "50%", background: beltColor, border: user.belt === "BLACK" ? "1px solid #3d4943" : undefined, display: "inline-block" }} />
                  <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.1em" }}>{user.belt} Belt</span>
                </div>
              )}
              <span style={{ fontSize: "0.6875rem", color: "#47464c" }}>@{user.userName}</span>
            </div>
          </div>
        </div>

        {/* Tabs */}
        <div style={{ display: "flex", borderBottom: "1px solid rgba(61,73,67,0.2)", marginBottom: "2rem" }}>
          {(["profile", "security", "sessions"] as Tab[]).map(t => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{ padding: "0.85rem 1.5rem", background: "none", border: "none", borderBottom: `2px solid ${tab === t ? "#68dbae" : "transparent"}`, color: tab === t ? "#68dbae" : "#87948c", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.12em", cursor: "pointer", transition: "all 0.2s" }}
            >
              {t === "profile" ? "Personal Info" : t === "security" ? "Security" : "Sessions"}
            </button>
          ))}
        </div>

        {/* ── Profile tab ── */}
        {tab === "profile" && (
          <form onSubmit={e => { e.preventDefault(); setProfileMsg(null); profileMutation.mutate(); }} style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
              <div>
                <label style={labelStyle}>First Name</label>
                <input style={inputStyle} value={profileForm.firstName} onChange={e => setProfileForm(f => ({ ...f, firstName: e.target.value }))} required
                  onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                  onBlur={e => (e.currentTarget.style.boxShadow = "none")} />
              </div>
              <div>
                <label style={labelStyle}>Last Name</label>
                <input style={inputStyle} value={profileForm.lastName} onChange={e => setProfileForm(f => ({ ...f, lastName: e.target.value }))} required
                  onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                  onBlur={e => (e.currentTarget.style.boxShadow = "none")} />
              </div>
            </div>

            <div>
              <label style={labelStyle}>Email Address</label>
              <input type="email" style={inputStyle} value={profileForm.email} onChange={e => setProfileForm(f => ({ ...f, email: e.target.value }))} required
                onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                onBlur={e => (e.currentTarget.style.boxShadow = "none")} />
            </div>

            {/* Belt */}
            <div>
              <label style={labelStyle}>Belt Rank</label>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {BELTS.map(b => (
                  <button
                    key={b}
                    type="button"
                    onClick={() => setProfileForm(f => ({ ...f, belt: b }))}
                    style={{
                      display: "flex", alignItems: "center", gap: 6, padding: "0.5rem 0.85rem", borderRadius: 2,
                      background: profileForm.belt === b ? "rgba(104,219,174,0.12)" : "transparent",
                      border: profileForm.belt === b ? "1px solid rgba(104,219,174,0.4)" : "1px solid rgba(61,73,67,0.4)",
                      color: profileForm.belt === b ? "#68dbae" : "#87948c",
                      fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em",
                      cursor: "pointer", transition: "all 0.15s",
                    }}
                  >
                    <span style={{ width: 7, height: 7, borderRadius: "50%", background: BELT_COLOR[b], border: b === "BLACK" ? "1px solid #3d4943" : undefined, display: "inline-block" }} />
                    {b}
                  </button>
                ))}
              </div>
            </div>

            {profileMsg && (
              <p style={{ fontSize: "0.8125rem", color: profileMsg.type === "ok" ? "#68dbae" : "#ffb4ab" }}>{profileMsg.text}</p>
            )}

            <button
              type="submit"
              disabled={profileMutation.isPending}
              style={{ alignSelf: "flex-start", background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.15em", padding: "0.85rem 2rem", border: "none", borderRadius: 4, cursor: "pointer", opacity: profileMutation.isPending ? 0.7 : 1 }}
            >
              {profileMutation.isPending ? "Saving…" : "Save Changes"}
            </button>
          </form>
        )}

        {/* ── Security tab ── */}
        {tab === "security" && (
          <form onSubmit={e => { e.preventDefault(); setPwMsg(null); pwMutation.mutate(); }} style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            {[
              { label: "Current Password", key: "oldPassword" as const },
              { label: "New Password",     key: "newPassword" as const },
              { label: "Confirm New Password", key: "confirmPassword" as const },
            ].map(row => (
              <div key={row.key}>
                <label style={labelStyle}>{row.label}</label>
                <input
                  type="password"
                  style={inputStyle}
                  value={pwForm[row.key]}
                  onChange={e => setPwForm(f => ({ ...f, [row.key]: e.target.value }))}
                  required
                  onFocus={e => (e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.3)")}
                  onBlur={e => (e.currentTarget.style.boxShadow = "none")}
                />
              </div>
            ))}

            {pwMsg && (
              <p style={{ fontSize: "0.8125rem", color: pwMsg.type === "ok" ? "#68dbae" : "#ffb4ab" }}>{pwMsg.text}</p>
            )}

            <button
              type="submit"
              disabled={pwMutation.isPending}
              style={{ alignSelf: "flex-start", background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.15em", padding: "0.85rem 2rem", border: "none", borderRadius: 4, cursor: "pointer", opacity: pwMutation.isPending ? 0.7 : 1 }}
            >
              {pwMutation.isPending ? "Updating…" : "Change Password"}
            </button>
          </form>
        )}

        {/* ── Sessions tab ── */}
        {tab === "sessions" && (
          <div>
            {!sessions || sessions.length === 0 ? (
              <div style={{ textAlign: "center", padding: "3rem 0", color: "#47464c" }}>
                <span className="material-symbols-outlined" style={{ fontSize: 40, display: "block", marginBottom: 12 }}>video_library</span>
                <p style={{ fontSize: "0.875rem" }}>No sessions yet. Upload a video from the Studio.</p>
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {sessions.map(pub => {
                  const statusColor = pub.status === "COMPLETED" ? "#68dbae" : pub.status === "PROCESSING" ? "#f5a623" : pub.status === "ERROR" ? "#ffb4ab" : "#87948c";
                  return (
                    <div
                      key={pub.id}
                      onClick={() => pub.status === "COMPLETED" && router.push(`/analysis/${pub.id}`)}
                      style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "1rem 1.25rem", background: "#1b1b1d", borderRadius: 4, border: "1px solid rgba(61,73,67,0.12)", cursor: pub.status === "COMPLETED" ? "pointer" : "default", transition: "border-color 0.15s" }}
                      onMouseEnter={e => { if (pub.status === "COMPLETED") (e.currentTarget as HTMLElement).style.borderColor = "rgba(104,219,174,0.25)"; }}
                      onMouseLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = "rgba(61,73,67,0.12)"; }}
                    >
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <p style={{ margin: 0, fontWeight: 600, fontSize: "0.875rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{pub.title}</p>
                        {pub.primaryDetectedClass && (
                          <p style={{ margin: "4px 0 0", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.08em", color: "#68dbae" }}>
                            {pub.primaryDetectedClass}
                          </p>
                        )}
                      </div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                        <span style={{ width: 6, height: 6, borderRadius: "50%", background: statusColor, display: "inline-block" }} />
                        <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.08em", color: statusColor }}>
                          {pub.status}
                        </span>
                        {pub.status === "COMPLETED" && (
                          <span className="material-symbols-outlined" style={{ fontSize: 16, color: "#47464c" }}>chevron_right</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Sign out */}
        <div style={{ marginTop: "3rem", paddingTop: "2rem", borderTop: "1px solid rgba(61,73,67,0.15)" }}>
          <button
            onClick={handleSignOut}
            style={{ display: "flex", alignItems: "center", gap: 8, background: "none", border: "1px solid rgba(61,73,67,0.4)", color: "#87948c", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.12em", padding: "0.75rem 1.25rem", borderRadius: 4, cursor: "pointer" }}
          >
            <span className="material-symbols-outlined" style={{ fontSize: 16 }}>logout</span>
            Sign Out
          </button>
        </div>
      </main>
    </div>
  );
}
