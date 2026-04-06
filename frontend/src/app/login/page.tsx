"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { login, signUp } from "@/lib/userService";
import { useAuthStore } from "@/store/authStore";

const BELTS = ["WHITE", "BLUE", "PURPLE", "BROWN", "BLACK"] as const;

const BELT_COLORS: Record<string, string> = {
  WHITE:  "bg-[#e5e1e4]",
  BLUE:   "bg-[#3b6fd4]",
  PURPLE: "bg-[#7e3fa0]",
  BROWN:  "bg-[#6b3f1f]",
  BLACK:  "bg-[#1a1a1a] border border-[#3d4943]",
};

export default function LoginPage() {
  const router = useRouter();
  const { user, setAuth } = useAuthStore();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [mounted, setMounted] = useState(false);

  const [form, setForm] = useState({
    userName: "",
    firstName: "",
    lastName: "",
    email: "",
    belt: "WHITE" as (typeof BELTS)[number],
    password: "",
  });

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => { if (mounted && user) router.replace("/"); }, [mounted, user, router]);

  const authMutation = useMutation({
    mutationFn: async () => {
      if (mode === "login") {
        return login({ userName: form.userName, password: form.password });
      } else {
        return signUp({
          userName: form.userName,
          firstName: form.firstName,
          lastName: form.lastName,
          email: form.email,
          belt: form.belt,
          password: form.password,
        });
      }
    },
    onSuccess: (data) => {
      setAuth(data.serviceToken, data.user);
      localStorage.setItem("serviceToken", data.serviceToken);
      router.replace("/");
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { message?: string } } })
        ?.response?.data?.message;
      setError(msg || (mode === "login" ? "Invalid credentials" : "Registration failed"));
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (form.password.length < 6) { setError("Password must be at least 6 characters"); return; }
    authMutation.mutate();
  };

  const field = (key: keyof typeof form, value: string) =>
    setForm((f) => ({ ...f, [key]: value }));

  if (!mounted) return null;

  return (
    <div
      className="min-h-screen flex flex-col"
      style={{ background: "#131315", color: "#e5e1e4" }}
    >
      {/* Top nav */}
      <nav
        className="fixed top-0 w-full z-50 flex items-center justify-between px-6 h-16"
        style={{ background: "rgba(19,19,21,0.75)", backdropFilter: "blur(12px)" }}
      >
        <span className="material-symbols-outlined cursor-pointer" style={{ color: "#68dbae" }}>
          menu
        </span>
        <h1
          style={{
            fontFamily: "'Space Grotesk', sans-serif",
            fontWeight: 700,
            letterSpacing: "0.2em",
            color: "#e5e1e4",
            fontSize: "1.1rem",
          }}
        >
          SILENT DOJO
        </h1>
        <div style={{ width: 24 }} />
      </nav>

      {/* Main */}
      <main
        className="flex-grow flex items-center justify-center px-6 pt-20 pb-12"
        style={{
          backgroundImage:
            "linear-gradient(rgba(19,19,21,0.88),rgba(19,19,21,0.88)), url(https://images.unsplash.com/photo-1555597673-b21d5c935865?q=80&w=2000&auto=format&fit=crop)",
          backgroundSize: "cover",
          backgroundPosition: "center",
        }}
      >
        {/* Card */}
        <div
          className="w-full max-w-md overflow-hidden shadow-2xl"
          style={{ background: "#1b1b1d", border: "1px solid rgba(61,73,67,0.3)" }}
        >
          {/* Tabs */}
          <div style={{ display: "flex", borderBottom: "1px solid rgba(61,73,67,0.2)" }}>
            {(["login", "signup"] as const).map((m) => (
              <button
                key={m}
                onClick={() => { setMode(m); setError(""); }}
                style={{
                  flex: 1,
                  padding: "1.2rem",
                  fontSize: "0.625rem",
                  fontFamily: "'Space Grotesk', sans-serif",
                  fontWeight: 700,
                  letterSpacing: "0.2em",
                  textTransform: "uppercase",
                  color: mode === m ? "#68dbae" : "#87948c",
                  borderBottom: mode === m ? "2px solid #68dbae" : "2px solid transparent",
                  background: "transparent",
                  cursor: "pointer",
                  transition: "color 0.2s",
                }}
              >
                {m === "login" ? "Log In" : "Create Account"}
              </button>
            ))}
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} style={{ padding: "2rem", display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            {/* Signup extra fields */}
            {mode === "signup" && (
              <>
                <LabelInput
                  label="First Name"
                  type="text"
                  value={form.firstName}
                  onChange={(v) => field("firstName", v)}
                  placeholder="John"
                  required
                />
                <LabelInput
                  label="Last Name"
                  type="text"
                  value={form.lastName}
                  onChange={(v) => field("lastName", v)}
                  placeholder="Danaher"
                  required
                />
                <LabelInput
                  label="Email Address"
                  type="email"
                  value={form.email}
                  onChange={(v) => field("email", v)}
                  placeholder="practitioner@silentdojo.com"
                  required
                />
                {/* Belt selector */}
                <div>
                  <label style={{ display: "block", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#87948c", marginBottom: "0.75rem" }}>
                    Belt Rank
                  </label>
                  <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                    {BELTS.map((b) => (
                      <button
                        key={b}
                        type="button"
                        onClick={() => field("belt", b)}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: "0.4rem",
                          padding: "0.4rem 0.75rem",
                          borderRadius: "0.125rem",
                          background: form.belt === b ? "rgba(104,219,174,0.15)" : "transparent",
                          border: form.belt === b ? "1px solid rgba(104,219,174,0.5)" : "1px solid rgba(61,73,67,0.4)",
                          color: form.belt === b ? "#68dbae" : "#87948c",
                          fontSize: "0.625rem",
                          fontFamily: "'Manrope', sans-serif",
                          fontWeight: 700,
                          textTransform: "uppercase",
                          letterSpacing: "0.1em",
                          cursor: "pointer",
                          transition: "all 0.15s",
                        }}
                      >
                        <span
                          style={{
                            width: 8,
                            height: 8,
                            borderRadius: "50%",
                            display: "inline-block",
                            background: b === "WHITE" ? "#e5e1e4" : b === "BLUE" ? "#3b6fd4" : b === "PURPLE" ? "#7e3fa0" : b === "BROWN" ? "#6b3f1f" : "#1a1a1a",
                            border: b === "BLACK" ? "1px solid #3d4943" : undefined,
                          }}
                        />
                        {b}
                      </button>
                    ))}
                  </div>
                </div>
              </>
            )}

            {/* Username */}
            <LabelInput
              label="Username"
              type="text"
              value={form.userName}
              onChange={(v) => field("userName", v)}
              placeholder="your_username"
              required
            />

            {/* Password */}
            <div>
              <label style={{ display: "block", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#87948c", marginBottom: "0.5rem" }}>
                Password
              </label>
              <div style={{ position: "relative" }}>
                <input
                  type={showPassword ? "text" : "password"}
                  value={form.password}
                  onChange={(e) => field("password", e.target.value)}
                  placeholder="••••••••••••"
                  required
                  style={{
                    width: "100%",
                    background: "#201f21",
                    border: "none",
                    color: "#e5e1e4",
                    fontFamily: "'Manrope', sans-serif",
                    fontSize: "0.875rem",
                    padding: "1rem 3rem 1rem 1rem",
                    outline: "none",
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  style={{
                    position: "absolute",
                    right: "0.75rem",
                    top: "50%",
                    transform: "translateY(-50%)",
                    background: "none",
                    border: "none",
                    color: "#87948c",
                    cursor: "pointer",
                    lineHeight: 1,
                  }}
                >
                  <span className="material-symbols-outlined" style={{ fontSize: 18 }}>
                    {showPassword ? "visibility_off" : "visibility"}
                  </span>
                </button>
              </div>
            </div>

            {/* Error */}
            {error && (
              <p style={{ fontSize: "0.75rem", color: "#ffb4ab", fontFamily: "'Manrope', sans-serif" }}>
                {error}
              </p>
            )}

            {/* Submit */}
            <button
              type="submit"
              disabled={authMutation.isPending}
              style={{
                width: "100%",
                background: "#26a37a",
                color: "#003121",
                fontFamily: "'Space Grotesk', sans-serif",
                fontWeight: 700,
                fontSize: "0.75rem",
                letterSpacing: "0.2em",
                textTransform: "uppercase",
                padding: "1.2rem",
                border: "none",
                cursor: authMutation.isPending ? "not-allowed" : "pointer",
                opacity: authMutation.isPending ? 0.7 : 1,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "0.5rem",
                transition: "all 0.2s",
              }}
            >
              {authMutation.isPending ? (
                <>
                  <span className="material-symbols-outlined" style={{ fontSize: 16, animation: "spin 1s linear infinite" }}>
                    refresh
                  </span>
                  {mode === "login" ? "Entering..." : "Creating..."}
                </>
              ) : (
                mode === "login" ? "ENTER THE DOJO" : "JOIN THE DOJO"
              )}
            </button>
          </form>

          {/* Accent line */}
          <div style={{ height: 3, width: "33%", background: "#68dbae", marginLeft: "auto", opacity: 0.4 }} />
        </div>
      </main>

      {/* Footer */}
      <footer style={{ background: "#131315", padding: "2rem 1.5rem" }}>
        <div style={{ maxWidth: 480, margin: "0 auto", display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "2rem" }}>
            {["Terms", "Privacy", "Support"].map((link, i) => (
              <React.Fragment key={link}>
                {i > 0 && <span style={{ width: 4, height: 4, borderRadius: "50%", background: "#3d4943", display: "inline-block" }} />}
                <a href="#" style={{ fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.2em", color: "#e5e1e4", textDecoration: "none" }}>
                  {link}
                </a>
              </React.Fragment>
            ))}
          </div>
          <p style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", letterSpacing: "0.15em", color: "#87948c", textTransform: "uppercase" }}>
            © 2024 Silent Dojo Martial Arts Research
          </p>
        </div>
      </footer>

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}

// ---- Helper component ----

function LabelInput({
  label, type, value, onChange, placeholder, required,
}: {
  label: string;
  type: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  required?: boolean;
}) {
  return (
    <div>
      <label style={{ display: "block", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#87948c", marginBottom: "0.5rem" }}>
        {label}
      </label>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        required={required}
        style={{
          width: "100%",
          background: "#201f21",
          border: "none",
          color: "#e5e1e4",
          fontFamily: "'Manrope', sans-serif",
          fontSize: "0.875rem",
          padding: "1rem",
          outline: "none",
        }}
        onFocus={(e) => { e.currentTarget.style.boxShadow = "0 0 0 1px rgba(104,219,174,0.4)"; }}
        onBlur={(e) => { e.currentTarget.style.boxShadow = "none"; }}
      />
    </div>
  );
}
