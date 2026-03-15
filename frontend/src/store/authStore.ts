"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { UserDto } from "@/lib/types";

interface AuthState {
    serviceToken: string | null;
    user: UserDto | null;
    setAuth: (token: string, user: UserDto) => void;
    clearAuth: () => void;
}

export const useAuthStore = create<AuthState>()(
    persist(
        (set) => ({
            serviceToken: null,
            user: null,
            setAuth: (serviceToken, user) => set({ serviceToken, user }),
            clearAuth: () => set({ serviceToken: null, user: null }),
        }),
        { name: "bjj-auth" }
    )
);
