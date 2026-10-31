"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { CohortInfo } from "@/lib/types";

interface CohortContextValue {
  cohorts: CohortInfo[];
  selectedCohortId: string;
  currentCohort: CohortInfo | null;
  loading: boolean;
  error: string | null;
  setSelectedCohortId: (id: string) => void;
  refreshCohorts: () => Promise<void>;
}

const CohortContext = createContext<CohortContextValue | undefined>(undefined);

export const CohortProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [cohorts, setCohorts] = useState<CohortInfo[]>([]);
  const [selectedCohortId, setSelectedCohortIdState] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchCohorts = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/cohorts");
      if (!res.ok) {
        let msg = `Không thể tải danh sách cohort (${res.status})`;
        try {
          const body = await res.json();
          if (body.detail || body.error) {
            msg = body.detail || body.error;
          }
        } catch {
          // Response is not JSON
        }
        setError(msg);
        setCohorts([]);
        setSelectedCohortIdState("");
        return;
      }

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
      } else {
        setSelectedCohortIdState("");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Lỗi kết nối mạng đến máy chủ";
      console.error("Lỗi tải cohorts:", err);
      setError(msg);
      setCohorts([]);
      setSelectedCohortIdState("");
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
        error,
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
