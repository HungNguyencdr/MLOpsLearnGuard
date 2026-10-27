"use client";

import { useCallback, useEffect, useState } from "react";
import type { CaseDecision, Intervention } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";
import { CaseDecisionCard } from "./CaseDecisionCard";
import { InterventionTimeline } from "./InterventionTimeline";

export function CaseWorkflow({ predictionId }: { predictionId: string }) {
  const [history, setHistory] = useState<CaseDecision[]>([]);
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    try {
      const [decisions, actions] = await Promise.all([
        requestJson<{ items: CaseDecision[] }>(`/api/predictions/${encodeURIComponent(predictionId)}/case-decisions`),
        requestJson<{ items: Intervention[] }>(`/api/predictions/${encodeURIComponent(predictionId)}/interventions`),
      ]);
      setHistory(decisions.items); setInterventions(actions.items); setError("");
    } catch (cause) { setError(errorMessage(cause)); }
  }, [predictionId]);
  useEffect(() => { void reload(); }, [reload]);
  return <>{error && <p className="ui-message" role="alert">{error}</p>}<CaseDecisionCard predictionId={predictionId} history={history} onSaved={reload} /><InterventionTimeline latestDecision={history[0] || null} interventions={interventions} onSaved={reload} /></>;
}
