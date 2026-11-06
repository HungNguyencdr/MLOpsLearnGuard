"use client";

import React from "react";
import { CohortProvider } from "@/context/CohortContext";
import { AppShell } from "@/components/layout/AppShell";

export function AuthGate({ children }: { children: React.ReactNode }) {
  return (
    <CohortProvider>
      <AppShell>{children}</AppShell>
    </CohortProvider>
  );
}
