"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { CohortInfo } from "@/lib/types";

interface CohortContextValue {
  cohorts: CohortInfo[];
  selectedCohortId: string;
  currentCohort: CohortInfo | null;
  loading: boolean;
  setSelectedCohortId: (id: string) => void;
  refreshCohorts: () => Promise<void>;
}

const CohortContext = createContext<CohortContextValue | undefined>(undefined);

export const CohortProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [cohorts, setCohorts] = useState<CohortInfo[]>([]);
  const [selectedCohortId, setSelectedCohortIdState] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const fetchCohorts = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/cohorts");
      if (res.ok) {
        const data = await res.json();
        const items: CohortInfo[] = data.items || [];
        setCohorts(items);

        // Đọc từ localStorage nếu có
        const saved = typeof window !== "undefined" ? localStorage.getItem("learnguard_cohort") : null;
        if (saved && items.some((c) => c.cohort_id === saved)) {
          setSelectedCohortIdState(saved);
        } else if (items.length > 0) {
          const demo = items.find((c) => c.cohort_id === "DEMO|2026J");
          setSelectedCohortIdState(demo ? demo.cohort_id : items[0].cohort_id);
        }
      }
    } catch (err) {
      console.error("Lỗi tải cohorts:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCohorts();
  }, []);

  const setSelectedCohortId = (id: string) => {
    setSelectedCohortIdState(id);
    if (typeof window !== "undefined") {
      localStorage.setItem("learnguard_cohort", id);
    }
  };

  const currentCohort = cohorts.find((c) => c.cohort_id === selectedCohortId) || null;

  return (
    <CohortContext.Provider
      value={{
        cohorts,
        selectedCohortId,
        currentCohort,
        loading,
        setSelectedCohortId,
        refreshCohorts: fetchCohorts,
      }}
    >
      {children}
    </CohortContext.Provider>
  );
};

export const useCohort = (): CohortContextValue => {
  const context = useContext(CohortContext);
  if (!context) {
    throw new Error("useCohort phải được dùng bên trong CohortProvider");
  }
  return context;
};
