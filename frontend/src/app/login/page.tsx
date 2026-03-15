"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, Eye, EyeOff, Loader2, Shield } from "lucide-react";
import { login, signUp } from "@/lib/userService";
import { useAuthStore } from "@/store/authStore";

export default function LoginPage() {
    const router = useRouter();
    const { user, setAuth } = useAuthStore();
    const [mode, setMode] = useState<"login" | "signup">("login");
    const [showPassword, setShowPassword] = useState(false);
    const [error, setError] = useState("");
    const [mounted, setMounted] = useState(false);

    useEffect(() => {
        setMounted(true);
    }, []);

    const [form, setForm] = useState({
        userName: "",
        fullName: "",
        email: "",
        password: "",
        belt: "WHITE",
    });

    const authMutation = useMutation({
        mutationFn: async () => {
            if (mode === "login") {
                return login({ userName: form.userName, password: form.password });
            }

            const parts = form.fullName.trim().split(/\s+/).filter(Boolean);
            const firstName = parts[0] ?? "User";
            const lastName = parts.slice(1).join(" ") || "BJJ";
            const fallbackUserName = form.email.split("@")[0] || `user${Date.now()}`;

            return signUp({
                userName:
                    mode === "signup"
                        ? form.userName.trim()
                        : form.userName.trim() || fallbackUserName,
                password: form.password,
                firstName,
                lastName,
                email: form.email,
                belt: form.belt,
            });
        },
        onSuccess: (data) => {
            localStorage.setItem("serviceToken", data.serviceToken);
            setAuth(data.serviceToken, data.user);
            router.replace("/");
        },
        onError: (error: any) => {
            let errorMsg = mode === "login"
                ? "Credenciales incorrectas."
                : "No se pudo crear la cuenta. Revisa tus datos.";

            // Catch Axios backend validation errors
            if (error.response?.status === 400) {
                const data = error.response.data;
                if (data?.globalError) {
                    errorMsg = data.globalError;
                } else if (data?.fieldErrors) {
                    errorMsg = "Revisa los datos introducidos. Faltan campos o son inválidos.";
                } else {
                    errorMsg = "Error 400: El nombre de usuario ya existe o los datos son inválidos.";
                }
            }

            setError(errorMsg);
        },
    });

    const canSubmit = useMemo(() => {
        if (mode === "login") {
            return form.userName.trim().length > 0 && form.password.length > 0;
        }
        return form.fullName.trim().length > 0 && form.userName.trim().length > 0 && form.email.trim().length > 0 && form.password.length >= 6;
    }, [form, mode]);

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (!canSubmit) return;
        setError("");
        authMutation.mutate();
    };

    useEffect(() => {
        if (mounted && user) {
            router.replace("/");
        }
    }, [mounted, user, router]);

    if (!mounted || user) {
        return null;
    }

    return (
        <main className="relative min-h-screen overflow-hidden bg-[#060606] px-4">
            <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(245,158,11,0.16),transparent_48%)]" />

            <header className="relative mx-auto flex h-16 w-full max-w-7xl items-center justify-between">
                <div className="flex items-center gap-3">
                    <div className="flex h-8 w-8 items-center justify-center rounded-md bg-amber-400">
                        <Shield className="h-4 w-4 text-zinc-950" />
                    </div>
                    <div>
                        <p className="text-xs font-semibold tracking-[0.2em] text-amber-200 uppercase">
                            Alpha Wolf Pack
                        </p>
                        <p className="text-[11px] text-zinc-500">Jiu-Jitsu Academy</p>
                    </div>
                </div>
                <p className="text-[11px] tracking-[0.18em] text-zinc-500 uppercase">Área privada</p>
            </header>

            <div className="relative z-10 flex min-h-[calc(100vh-4rem)] w-full items-center justify-center py-10">
                <div className="w-full max-w-md shrink-0 rounded-xl border border-zinc-800 bg-[#0f0f10] p-6 shadow-[0_20px_80px_rgba(0,0,0,0.65)]">
                    <h1 className="text-center text-3xl font-bold text-zinc-100">Bienvenido a la manada</h1>
                    <p className="mt-2 text-center text-sm text-zinc-500">
                        Accede a tu cuenta o crea una nueva para empezar.
                    </p>

                    <div className="mt-6 flex rounded-md border border-zinc-800 bg-zinc-900/70 p-0.5">
                        {(["login", "signup"] as const).map((item) => (
                            <button
                                key={item}
                                type="button"
                                onClick={() => {
                                    setMode(item);
                                    setError("");
                                }}
                                className={`flex-1 rounded-sm py-2 text-sm font-semibold transition-colors ${mode === item ? "bg-amber-400 text-zinc-950" : "text-zinc-500 hover:text-zinc-200"
                                    }`}
                            >
                                {item === "login" ? "Iniciar sesión" : "Crear cuenta"}
                            </button>
                        ))}
                    </div>

                    <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4">
                        {mode === "signup" && (
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="fullName" className="text-sm font-medium text-zinc-300">Nombre completo</label>
                                <input
                                    id="fullName"
                                    type="text"
                                    required
                                    value={form.fullName}
                                    onChange={(e) => setForm((prev) => ({ ...prev, fullName: e.target.value }))}
                                    className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition-colors focus:border-amber-400/70"
                                    placeholder="Tu nombre"
                                />
                            </div>
                        )}

                        {mode === "signup" && (
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="userName" className="text-sm font-medium text-zinc-300">Usuario</label>
                                <input
                                    id="userName"
                                    type="text"
                                    required
                                    value={form.userName}
                                    onChange={(e) => setForm((prev) => ({ ...prev, userName: e.target.value }))}
                                    className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition-colors focus:border-amber-400/70"
                                    placeholder="tu_usuario"
                                />
                            </div>
                        )}

                        <div className="flex flex-col gap-1.5">
                            <label htmlFor="emailOrUser" className="text-sm font-medium text-zinc-300">
                                {mode === "login" ? "Usuario" : "Correo electrónico"}
                            </label>
                            <input
                                id="emailOrUser"
                                type={mode === "login" ? "text" : "email"}
                                autoComplete={mode === "login" ? "username" : "email"}
                                required
                                value={mode === "login" ? form.userName : form.email}
                                onChange={(e) =>
                                    setForm((prev) => ({
                                        ...prev,
                                        [mode === "login" ? "userName" : "email"]: e.target.value,
                                    }))
                                }
                                className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition-colors focus:border-amber-400/70"
                                placeholder={mode === "login" ? "tu_usuario" : "tu@email.com"}
                            />
                        </div>

                        {mode === "signup" && (
                            <div className="flex flex-col gap-1.5">
                                <label htmlFor="belt" className="text-sm font-medium text-zinc-300">Cinturón BJJ</label>
                                <select
                                    id="belt"
                                    value={form.belt}
                                    onChange={(e) => setForm((prev) => ({ ...prev, belt: e.target.value }))}
                                    className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2.5 text-sm text-zinc-100 outline-none transition-colors focus:border-amber-400/70"
                                >
                                    <option value="WHITE">Blanco</option>
                                    <option value="BLUE">Azul</option>
                                    <option value="PURPLE">Morado</option>
                                    <option value="BROWN">Marrón</option>
                                    <option value="BLACK">Negro</option>
                                </select>
                            </div>
                        )}

                        <div className="flex flex-col gap-1.5">
                            <div className="flex items-center justify-between">
                                <label htmlFor="password" className="text-sm font-medium text-zinc-300">Contraseña</label>
                                {mode === "login" && (
                                    <button type="button" className="text-xs text-zinc-500 hover:text-amber-300">
                                        ¿Olvidaste tu contraseña?
                                    </button>
                                )}
                            </div>

                            <div className="relative">
                                <input
                                    id="password"
                                    type={showPassword ? "text" : "password"}
                                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                                    required
                                    value={form.password}
                                    onChange={(e) => setForm((prev) => ({ ...prev, password: e.target.value }))}
                                    className="w-full rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2.5 pr-10 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition-colors focus:border-amber-400/70"
                                    placeholder={mode === "signup" ? "Mínimo 6 caracteres" : "••••••••"}
                                />
                                <button
                                    type="button"
                                    onClick={() => setShowPassword((prev) => !prev)}
                                    className="absolute top-1/2 right-3 -translate-y-1/2 text-zinc-500 hover:text-zinc-200"
                                    aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                                >
                                    {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                                </button>
                            </div>
                        </div>

                        {error && (
                            <p className="rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-400">{error}</p>
                        )}

                        <button
                            type="submit"
                            disabled={!canSubmit || authMutation.isPending}
                            className="mt-1 flex w-full items-center justify-center gap-2 rounded-md bg-amber-400 py-2.5 text-sm font-semibold text-zinc-950 transition-all hover:bg-amber-300 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            {authMutation.isPending ? (
                                <Loader2 size={16} className="animate-spin" />
                            ) : (
                                <>
                                    {mode === "login" ? "Entrar" : "Crear cuenta"}
                                    <ArrowRight size={15} />
                                </>
                            )}
                        </button>
                    </form>

                    <div className="mt-6">
                        <div className="mb-4 flex items-center gap-3">
                            <div className="h-px flex-1 bg-zinc-800" />
                            <span className="text-xs text-zinc-500">o continúa con</span>
                            <div className="h-px flex-1 bg-zinc-800" />
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                            <button
                                type="button"
                                className="rounded-md border border-zinc-800 bg-zinc-900 py-2.5 text-sm font-medium text-zinc-300 transition-colors hover:bg-zinc-800"
                            >
                                Google
                            </button>
                            <button
                                type="button"
                                className="rounded-md border border-zinc-800 bg-zinc-900 py-2.5 text-sm font-medium text-zinc-300 transition-colors hover:bg-zinc-800"
                            >
                                Apple
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </main>
    );
}
