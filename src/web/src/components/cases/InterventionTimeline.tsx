"use client";

import { useState } from "react";
import type { CaseDecision, Intervention } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";

export function InterventionTimeline({ latestDecision, interventions, onSaved }: {
  latestDecision: CaseDecision | null;
  interventions: Intervention[];
  onSaved: () => Promise<void>;
}) {
  const [action, setAction] = useState("");
  const [owner, setOwner] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function addIntervention() {
    if (!latestDecision || !action.trim() || !owner.trim()) { setMessage("Cần nhập hành động và người thực hiện."); return; }
    setBusy(true); setMessage("");
    try {
      await requestJson(`/api/case-decisions/${encodeURIComponent(latestDecision.decision_id)}/interventions`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: action.trim(), owner: owner.trim() }) });
      setAction(""); await onSaved(); setMessage("Đã tạo hành động hỗ trợ.");
    } catch (cause) { setMessage(errorMessage(cause)); }
    finally { setBusy(false); }
  }

  async function addFollowUp(interventionId: string) {
    const note = notes[interventionId]?.trim();
    if (!note) { setMessage("Cần nhập ghi chú theo dõi."); return; }
    setBusy(true); setMessage("");
    try {
      await requestJson(`/api/interventions/${encodeURIComponent(interventionId)}/follow-ups`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) });
      setNotes((current) => ({ ...current, [interventionId]: "" }));
      await onSaved(); setMessage("Đã lưu ghi chú theo dõi.");
    } catch (cause) { setMessage(errorMessage(cause)); }
    finally { setBusy(false); }
  }

  return <section className="timeline-card"><h2>Can thiệp & theo dõi</h2>
    {!latestDecision && <p>Chưa có quyết định của cố vấn.</p>}
    {latestDecision?.disposition === "intervene" && <div className="timeline-form"><b>Tạo hành động hỗ trợ</b><input className="field-input" aria-label="Hành động hỗ trợ" value={action} onChange={(event) => setAction(event.target.value)} placeholder="Hành động hỗ trợ" /><input className="field-input" aria-label="Người thực hiện" value={owner} onChange={(event) => setOwner(event.target.value)} placeholder="Người thực hiện" /><button className="primary" disabled={busy} onClick={addIntervention}>Tạo can thiệp</button></div>}
    {interventions.map((item) => <div className="timeline-item" key={item.intervention_id}><span/><div><b>{item.action}</b><small>{item.owner} · {item.status}</small>
      {item.follow_ups?.map((follow) => <p className="follow-up" key={follow.follow_up_id}>{follow.note} · {new Date(follow.created_at).toLocaleDateString("vi-VN")}</p>)}
      <div className="timeline-form"><input className="field-input" aria-label={`Ghi chú theo dõi cho ${item.action}`} value={notes[item.intervention_id] || ""} onChange={(event) => setNotes((current) => ({ ...current, [item.intervention_id]: event.target.value }))} placeholder="Ghi chú follow-up" /><button className="secondary" disabled={busy} onClick={() => addFollowUp(item.intervention_id)}>Lưu follow-up</button></div>
    </div></div>)}
    {message && <p className="ui-message" role="status">{message}</p>}
  </section>;
}
