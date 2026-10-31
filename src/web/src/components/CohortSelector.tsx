"use client";

import React, { useMemo } from "react";
import { useCohort } from "@/context/CohortContext";

export const CohortSelector: React.FC = () => {
  const { cohorts, selectedCohortId, setSelectedCohortId, loading, error, refreshCohorts } = useCohort();

  // Extract unique modules
  const modules = useMemo(() => {
    const list: string[] = [];
    cohorts.forEach((c) => {
      if (!list.includes(c.code_module)) list.push(c.code_module);
    });
    return list;
  }, [cohorts]);

  // Current selected module and presentation
  const [currentModule, currentPresentation] = selectedCohortId.split("|");

  // Presentations for current module
  const presentations = useMemo(() => {
    return cohorts
      .filter((c) => c.code_module === currentModule)
      .map((c) => c.code_presentation);
  }, [cohorts, currentModule]);

  const handleModuleChange = (newModule: string) => {
    const matching = cohorts.filter((c) => c.code_module === newModule);
    if (matching.length > 0) {
      // Pick first matching or prefer same presentation if exists
      const samePres = matching.find((c) => c.code_presentation === currentPresentation);
      setSelectedCohortId(samePres ? samePres.cohort_id : matching[0].cohort_id);
    }
  };

  const handlePresentationChange = (newPresentation: string) => {
    const target = `${currentModule}|${newPresentation}`;
    if (cohorts.some((c) => c.cohort_id === target)) {
      setSelectedCohortId(target);
    }
  };

  if (error && cohorts.length === 0) {
    return (
      <div className="cohort-selector" style={{ alignItems: "center", gap: "8px" }}>
        <span style={{ fontSize: "12px", color: "var(--red)" }}>Lỗi kết nối</span>
        <button
          type="button"
          className="secondary"
          style={{ fontSize: "12px", padding: "4px 8px" }}
          onClick={() => void refreshCohorts()}
        >
          Thử lại
        </button>
      </div>
    );
  }

  if (loading && cohorts.length === 0) {
    return (
      <div className="cohort-selector">
        <label>
          <span>Học phần</span>
          <select disabled><option>Đang tải...</option></select>
        </label>
        <label>
          <span>Kỳ học</span>
          <select disabled><option>Đang tải...</option></select>
        </label>
      </div>
    );
  }

  return (
    <div className="cohort-selector" id="cohort-selector">
      <label>
        <span>Học phần</span>
        <select
          value={currentModule || ""}
          onChange={(e) => handleModuleChange(e.target.value)}
          aria-label="Chọn học phần"
        >
          {modules.map((m) => (
            <option key={m} value={m}>
              {m === "DEMO" ? "DEMO (Thử nghiệm)" : `Học phần ${m}`}
            </option>
          ))}
        </select>
      </label>

      <label>
        <span>Kỳ học</span>
        <select
          value={currentPresentation || ""}
          onChange={(e) => handlePresentationChange(e.target.value)}
          aria-label="Chọn kỳ học"
        >
          {presentations.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
};
