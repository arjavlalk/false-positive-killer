"use client";

import React, { createContext, useContext } from "react";
import type { SessionUser } from "@/lib/auth";

const AuthContext = createContext<SessionUser | null>(null);

export function AuthProvider({
  user,
  children,
}: {
  user: SessionUser | null;
  children: React.ReactNode;
}) {
  return <AuthContext.Provider value={user}>{children}</AuthContext.Provider>;
}

export function useAuthUser(): SessionUser | null {
  return useContext(AuthContext);
}
