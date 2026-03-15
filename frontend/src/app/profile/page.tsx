"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { updateProfile, changePassword } from "@/lib/userService";
import { useAuthStore } from "@/store/authStore";

export default function ProfilePage() {
    const router = useRouter();
    const { user, serviceToken, setAuth, clearAuth } = useAuthStore();
    const [isMounted, setIsMounted] = useState(false);

    useEffect(() => {
        setIsMounted(true);
    }, []);

    const [profileForm, setProfileForm] = useState({
        firstName: user?.firstName ?? "",
        lastName: user?.lastName ?? "",
        email: user?.email ?? "",
        belt: user?.belt ?? "WHITE",
    });
    const [pwForm, setPwForm] = useState({ oldPassword: "", newPassword: "", confirmPassword: "" });
    const [profileMsg, setProfileMsg] = useState("");
    const [pwMsg, setPwMsg] = useState("");

    // Use useEffect for navigation side-effects to avoid render-phase updates
    useEffect(() => {
        if (isMounted && !user?.id) {
            router.replace("/login");
        }
    }, [isMounted, user, router]);

    // Hooks must run unconditionally before any early returns
    const profileMutation = useMutation({
        mutationFn: () => updateProfile(user!.id!, profileForm),
        onSuccess: (updated) => {
            setAuth(serviceToken!, { ...user!, ...updated });
            setProfileMsg("Profile updated successfully.");
        },
        onError: () => setProfileMsg("Failed to update profile."),
    });

    const pwMutation = useMutation({
        mutationFn: () =>
            changePassword(user!.id!, {
                oldPassword: pwForm.oldPassword,
                newPassword: pwForm.newPassword,
            }),
        onSuccess: () => {
            setPwMsg("Password changed successfully.");
            setPwForm({ oldPassword: "", newPassword: "", confirmPassword: "" });
        },
        onError: () => setPwMsg("Incorrect current password."),
    });

    if (!isMounted || !user?.id) {
        return null;
    }

    const handleProfileSubmit = (e: React.FormEvent<HTMLFormElement>) => {
        e.preventDefault();
        setProfileMsg("");
        profileMutation.mutate();
    };

    const handlePwSubmit = (e: React.FormEvent<HTMLFormElement>) => {
        e.preventDefault();
        setPwMsg("");
        if (pwForm.newPassword !== pwForm.confirmPassword) {
            setPwMsg("New passwords do not match.");
            return;
        }
        pwMutation.mutate();
    };

    return (
        <main className="min-h-screen" style={{ background: "var(--background)" }}>
            {/* Header */}
            <header
                className="border-b px-8 py-4 flex items-center justify-between"
                style={{ borderColor: "var(--card-border)", background: "var(--card)" }}
            >
                <Link href="/" className="flex items-center gap-3">
                    <span className="text-2xl">🥋</span>
                    <span className="text-xl font-bold text-indigo-400">BJJ App</span>
                </Link>
                <button
                    onClick={() => {
                        clearAuth();
                        router.replace("/");
                    }}
                    className="text-sm bg-red-500/10 text-red-400 hover:bg-red-500/20 px-3 py-1.5 rounded-md transition-colors"
                >
                    Sign out
                </button>
            </header>

            <div className="max-w-2xl mx-auto px-6 py-10 flex flex-col gap-6">
                {/* Avatar block */}
                <div
                    className="rounded-2xl border p-6 flex items-center gap-5"
                    style={{ background: "var(--card)", borderColor: "var(--card-border)" }}
                >
                    <div className="w-16 h-16 rounded-full bg-indigo-500/20 flex items-center justify-center text-3xl font-bold text-indigo-300 border border-indigo-500/20 select-none">
                        {user.firstName?.[0]}
                        {user.lastName?.[0]}
                    </div>
                    <div>
                        <p className="text-xl font-bold text-white">
                            {user.firstName} {user.lastName}
                        </p>
                        <p className="text-slate-400 text-sm">@{user.userName}</p>
                        <span className="inline-block mt-1 text-xs text-indigo-300 bg-indigo-500/10 px-2 py-0.5 rounded-full border border-indigo-500/20">
                            {user.role}
                        </span>
                    </div>
                </div>

                {/* Update profile */}
                <div
                    className="rounded-2xl border p-6"
                    style={{ background: "var(--card)", borderColor: "var(--card-border)" }}
                >
                    <h2 className="text-lg font-semibold text-white mb-4">Edit Profile</h2>
                    <form onSubmit={handleProfileSubmit} className="flex flex-col gap-4">
                        <div className="grid grid-cols-2 gap-4">
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="firstName" className="text-sm font-medium text-slate-300">
                                    First name
                                </label>
                                <input
                                    id="firstName"
                                    type="text"
                                    required
                                    value={profileForm.firstName}
                                    onChange={(e) => setProfileForm({ ...profileForm, firstName: e.target.value })}
                                    className="rounded-lg px-4 py-2.5 text-sm bg-white/5 border border-white/10 text-white outline-none focus:border-indigo-500 transition-colors"
                                />
                            </div>
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="lastName" className="text-sm font-medium text-slate-300">
                                    Last name
                                </label>
                                <input
                                    id="lastName"
                                    type="text"
                                    required
                                    value={profileForm.lastName}
                                    onChange={(e) => setProfileForm({ ...profileForm, lastName: e.target.value })}
                                    className="rounded-lg px-4 py-2.5 text-sm bg-white/5 border border-white/10 text-white outline-none focus:border-indigo-500 transition-colors"
                                />
                            </div>
                        </div>
                        <div className="flex flex-col gap-1.5">
                            <label htmlFor="email" className="text-sm font-medium text-slate-300">
                                Email
                            </label>
                            <input
                                id="email"
                                type="email"
                                required
                                value={profileForm.email}
                                onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                                className="rounded-lg px-4 py-2.5 text-sm bg-white/5 border border-white/10 text-white outline-none focus:border-indigo-500 transition-colors"
                            />
                        </div>
                        <div className="flex flex-col gap-1.5">
                            <label htmlFor="belt" className="text-sm font-medium text-slate-300">
                                Belt
                            </label>
                            <select
                                id="belt"
                                value={profileForm.belt}
                                onChange={(e) => setProfileForm({ ...profileForm, belt: e.target.value })}
                                className="rounded-lg px-4 py-2.5 text-sm bg-white/5 border border-white/10 text-white outline-none focus:border-indigo-500 transition-colors"
                            >
                                <option value="WHITE">White</option>
                                <option value="BLUE">Blue</option>
                                <option value="PURPLE">Purple</option>
                                <option value="BROWN">Brown</option>
                                <option value="BLACK">Black</option>
                            </select>
                        </div>
                        {profileMsg && (
                            <p
                                className={`text-sm px-3 py-2 rounded-lg ${profileMsg.includes("successfully")
                                    ? "text-green-400 bg-green-500/10"
                                    : "text-red-400 bg-red-500/10"
                                    }`}
                            >
                                {profileMsg}
                            </p>
                        )}
                        <button
                            type="submit"
                            disabled={profileMutation.isPending}
                            className="self-start px-5 py-2.5 rounded-lg text-sm font-semibold text-white transition-all hover:opacity-90 active:scale-95 disabled:opacity-50"
                            style={{ background: "var(--primary)" }}
                        >
                            {profileMutation.isPending ? "Saving…" : "Save changes"}
                        </button>
                    </form>
                </div>

                {/* Change password */}
                <div
                    className="rounded-2xl border p-6"
                    style={{ background: "var(--card)", borderColor: "var(--card-border)" }}
                >
                    <h2 className="text-lg font-semibold text-white mb-4">Change Password</h2>
                    <form onSubmit={handlePwSubmit} className="flex flex-col gap-4">
                        {(
                            [
                                { id: "oldPassword", label: "Current password" },
                                { id: "newPassword", label: "New password" },
                                { id: "confirmPassword", label: "Confirm new password" },
                            ] as const
                        ).map(({ id, label }) => (
                            <div key={id} className="flex flex-col gap-1.5">
                                <label htmlFor={id} className="text-sm font-medium text-slate-300">
                                    {label}
                                </label>
                                <input
                                    id={id}
                                    type="password"
                                    required
                                    value={pwForm[id]}
                                    onChange={(e) => setPwForm({ ...pwForm, [id]: e.target.value })}
                                    className="rounded-lg px-4 py-2.5 text-sm bg-white/5 border border-white/10 text-white outline-none focus:border-indigo-500 transition-colors"
                                    placeholder="••••••••"
                                />
                            </div>
                        ))}
                        {pwMsg && (
                            <p
                                className={`text-sm px-3 py-2 rounded-lg ${pwMsg.includes("success")
                                    ? "text-green-400 bg-green-500/10"
                                    : "text-red-400 bg-red-500/10"
                                    }`}
                            >
                                {pwMsg}
                            </p>
                        )}
                        <button
                            type="submit"
                            disabled={pwMutation.isPending}
                            className="self-start px-5 py-2.5 rounded-lg text-sm font-semibold text-white transition-all hover:opacity-90 active:scale-95 disabled:opacity-50"
                            style={{ background: "var(--primary)" }}
                        >
                            {pwMutation.isPending ? "Changing…" : "Change password"}
                        </button>
                    </form>
                </div>
            </div>
        </main>
    );
}
