"use client";

import { useState, useEffect } from "react";
import { useMutation } from "@tanstack/react-query";
import { updateProfile, changePassword } from "@/lib/userService";
import { useAuthStore } from "@/store/authStore";

export function ProfileModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
    const { user, serviceToken, setAuth } = useAuthStore();
    const [activeTab, setActiveTab] = useState<"profile" | "password">("profile");

    const [profileForm, setProfileForm] = useState({
        firstName: user?.firstName ?? "",
        lastName: user?.lastName ?? "",
        email: user?.email ?? "",
        belt: user?.belt ?? "WHITE",
    });
    const [pwForm, setPwForm] = useState({ oldPassword: "", newPassword: "", confirmPassword: "" });
    const [profileMsg, setProfileMsg] = useState("");
    const [pwMsg, setPwMsg] = useState("");

    useEffect(() => {
        if (user) {
            setProfileForm({
                firstName: user.firstName ?? "",
                lastName: user.lastName ?? "",
                email: user.email ?? "",
                belt: user.belt ?? "WHITE",
            });
        }
    }, [user]);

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

    if (!isOpen || !user) return null;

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
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
            <div className="w-full max-w-md bg-[#0f0f10] border border-zinc-800/80 rounded-2xl overflow-hidden shadow-[0_20px_80px_rgba(0,0,0,0.65)] flex flex-col max-h-[90vh]">
                <div className="flex items-center justify-between p-5 border-b border-zinc-800">
                    <h2 className="text-lg font-bold">Editar Perfil</h2>
                    <button onClick={onClose} className="text-zinc-400 hover:text-white">&times;</button>
                </div>

                <div className="flex border-b border-zinc-800 text-sm">
                    <button
                        className={`flex-1 py-3 text-center font-medium transition-colors ${activeTab === "profile" ? "text-amber-400 border-b-2 border-amber-400" : "text-zinc-500 hover:text-zinc-300"}`}
                        onClick={() => setActiveTab("profile")}
                    >
                        Información
                    </button>
                    <button
                        className={`flex-1 py-3 text-center font-medium transition-colors ${activeTab === "password" ? "text-amber-400 border-b-2 border-amber-400" : "text-zinc-500 hover:text-zinc-300"}`}
                        onClick={() => setActiveTab("password")}
                    >
                        Contraseña
                    </button>
                </div>

                <div className="p-6 overflow-y-auto">
                    {activeTab === "profile" && (
                        <form onSubmit={handleProfileSubmit} className="flex flex-col gap-4">
                            <div className="grid grid-cols-2 gap-4">
                                <div className="flex flex-col gap-1.5">
                                    <label htmlFor="firstName" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Nombre</label>
                                    <input
                                        id="firstName"
                                        type="text" required
                                        value={profileForm.firstName}
                                        onChange={(e) => setProfileForm({ ...profileForm, firstName: e.target.value })}
                                        className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                    />
                                </div>
                                <div className="flex flex-col gap-1.5">
                                    <label htmlFor="lastName" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Apellidos</label>
                                    <input
                                        id="lastName"
                                        type="text" required
                                        value={profileForm.lastName}
                                        onChange={(e) => setProfileForm({ ...profileForm, lastName: e.target.value })}
                                        className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                    />
                                </div>
                            </div>
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="email" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Email</label>
                                <input
                                    id="email"
                                    type="email" required
                                    value={profileForm.email}
                                    onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                                    className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                />
                            </div>
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="belt" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Cinturón</label>
                                <select
                                    id="belt"
                                    value={profileForm.belt}
                                    onChange={(e) => setProfileForm({ ...profileForm, belt: e.target.value as "WHITE" | "BLUE" | "PURPLE" | "BROWN" | "BLACK" })}
                                    className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                >
                                    <option value="WHITE">Blanco</option>
                                    <option value="BLUE">Azul</option>
                                    <option value="PURPLE">Morado</option>
                                    <option value="BROWN">Marrón</option>
                                    <option value="BLACK">Negro</option>
                                </select>
                            </div>
                            {profileMsg && (
                                <p className={`text-xs px-3 py-2 rounded-md ${profileMsg.includes("success") ? "text-green-400 bg-green-500/10" : "text-red-400 bg-red-500/10"}`}>
                                    {profileMsg}
                                </p>
                            )}
                            <button
                                type="submit" disabled={profileMutation.isPending}
                                className="mt-2 w-full rounded-md bg-amber-400 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-300 disabled:opacity-50"
                            >
                                {profileMutation.isPending ? "Guardando..." : "Guardar cambios"}
                            </button>
                        </form>
                    )}

                    {activeTab === "password" && (
                        <form onSubmit={handlePwSubmit} className="flex flex-col gap-4">
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="oldPassword" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Contraseña Actual</label>
                                <input
                                    id="oldPassword"
                                    type="password" required
                                    value={pwForm.oldPassword}
                                    onChange={(e) => setPwForm({ ...pwForm, oldPassword: e.target.value })}
                                    className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                />
                            </div>
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="newPassword" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Nueva Contraseña</label>
                                <input
                                    id="newPassword"
                                    type="password" required minLength={6}
                                    value={pwForm.newPassword}
                                    onChange={(e) => setPwForm({ ...pwForm, newPassword: e.target.value })}
                                    className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                />
                            </div>
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="confirmPassword" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Confirmar Contraseña</label>
                                <input
                                    id="confirmPassword"
                                    type="password" required minLength={6}
                                    value={pwForm.confirmPassword}
                                    onChange={(e) => setPwForm({ ...pwForm, confirmPassword: e.target.value })}
                                    className="rounded-lg px-3 py-2 text-sm bg-zinc-900 border border-zinc-800 text-zinc-100 outline-none focus:border-amber-400"
                                />
                            </div>
                            {pwMsg && (
                                <p className={`text-xs px-3 py-2 rounded-md ${pwMsg.includes("success") ? "text-green-400 bg-green-500/10" : "text-red-400 bg-red-500/10"}`}>
                                    {pwMsg}
                                </p>
                            )}
                            <button
                                type="submit" disabled={pwMutation.isPending}
                                className="mt-2 w-full rounded-md bg-amber-400 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-300 disabled:opacity-50"
                            >
                                {pwMutation.isPending ? "Cambiando..." : "Cambiar contraseña"}
                            </button>
                        </form>
                    )}
                </div>
            </div>
        </div>
    );
}
