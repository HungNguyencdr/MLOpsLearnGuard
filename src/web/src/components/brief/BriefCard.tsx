"use client";

import { useCallback, useEffect, useState } from "react";
import type { AdvisorBrief } from "@/lib/types";
import { ClientApiError, errorMessage, requestJson } from "@/lib/client";
import { Icon } from "@/components/common/Icon";
import { StatusBadge } from "@/components/StatusBadge";

export function BriefCard({ predictionId }: { predictionId: string }) {
  const [brief, setBrief] = useState<AdvisorBrief | null>(null);
  const [editedText, setEditedText] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const result = await requestJson<AdvisorBrief>(`/api/predictions/${encodeURIComponent(predictionId)}/brief`);
      setBrief(result);
      setEditedText(result.revised_text || result.summary);
    } catch (cause) {
      if (cause instanceof ClientApiError && cause.status === 404) setBrief(null);
      else setMessage(errorMessage(cause));
    }
  }, [predictionId]);
  useEffect(() => { void load(); }, [load]);

  async function createBrief() {
    setBusy(true); setMessage("");
    try {
      await requestJson<AdvisorBrief>(`/api/predictions/${encodeURIComponent(predictionId)}/brief`, { method: "POST" });
      await load(); setMessage("Đã tạo brief. Hãy kiểm tra nội dung và bằng chứng trước khi duyệt.");
    } catch (cause) { setMessage(errorMessage(cause)); }
    finally { setBusy(false); }
  }

  async function review(decision: "approve" | "edit" | "reject") {
    if (!brief) return;
    if (!reason.trim() || (decision === "edit" && !editedText.trim())) {
      setMessage("Cần nhập lý do; khi chỉnh sửa, cần nhập nội dung mới."); return;
    }
    setBusy(true); setMessage("");
    try {
      await requestJson(`/api/briefs/${encodeURIComponent(brief.brief_id)}/reviews`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ base_version: brief.version, decision, reason: reason.trim(), edited_text: decision === "edit" ? editedText.trim() : null }),
      });
      setReason(""); await load(); setMessage("Đã lưu đánh giá của cố vấn.");
    } catch (cause) {
      setMessage(errorMessage(cause));
      if (cause instanceof ClientApiError && cause.status === 409) await load();
    } finally { setBusy(false); }
  }

  const finalReview = brief?.latest_review?.decision === "approve" || brief?.latest_review?.decision === "reject";
  return <section className="brief-card"><div className="brief-head"><div><span className="ai-mark"><Icon name="spark" size={16} /></span><div><h2>Advisor Brief</h2><small>{brief?.status === "BRIEF_FALLBACK" ? "Mẫu quy tắc dự phòng" : "Bản tóm tắt cần cố vấn duyệt"}</small></div></div><StatusBadge tone={brief?.status === "BRIEF_FALLBACK" ? "info" : "neutral"}>{brief?.status || "Chưa tạo"}</StatusBadge></div>
    {message && <p className="ui-message" role="status">{message}</p>}
    {!brief ? <button className="primary" disabled={busy} onClick={createBrief}>{busy ? "Đang tạo…" : "Tạo Advisor Brief"}</button> : <>
      {brief.status === "BRIEF_FALLBACK" && <div className="fallback-note"><b>BRIEF_FALLBACK</b>Nội dung được tạo từ mẫu quy tắc, cần cố vấn kiểm tra bằng chứng.</div>}
      <p className="brief-summary">{brief.summary}</p>
      {brief.observations.length > 0 && <div className="brief-details"><b>Quan sát và nguồn</b><ul>{brief.observations.map((item, index) => <li key={index}>{item.text} <small>[{item.evidence_refs.join(", ")}]</small></li>)}</ul></div>}
      {brief.uncertainties.length > 0 && <div className="brief-details"><b>Điều chưa chắc chắn</b><ul>{brief.uncertainties.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
      {brief.suggested_support_options.length > 0 && <div className="brief-details"><b>Hướng hỗ trợ để cân nhắc</b><ul>{brief.suggested_support_options.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
      {brief.latest_review && <p className="review-state">Đánh giá gần nhất: {brief.latest_review.decision} · phiên bản {brief.version}</p>}
      {!finalReview && <><label className="field-label" htmlFor="brief-edit">Nội dung chỉnh sửa (khi chọn Chỉnh sửa)</label><textarea id="brief-edit" value={editedText} onChange={(event) => setEditedText(event.target.value)} />
        <label className="field-label" htmlFor="brief-reason">Lý do đánh giá</label><input className="field-input" id="brief-reason" value={reason} onChange={(event) => setReason(event.target.value)} />
        <div className="brief-actions"><button disabled={busy} onClick={() => review("reject")}>Từ chối</button><button disabled={busy} onClick={() => review("edit")}>Lưu chỉnh sửa</button><button className="primary" disabled={busy} onClick={() => review("approve")}>Duyệt brief</button></div></>}
    </>}
  </section>;
}
