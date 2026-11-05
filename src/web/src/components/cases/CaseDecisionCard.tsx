"use client";

import { useState } from "react";
import type { CaseDecision } from "@/lib/types";
import { errorMessage, requestJson } from "@/lib/client";

type Disposition = "monitor" | "intervene" | "dismiss";

export function CaseDecisionCard({
  predictionId,
  onSaved,
}: {
  predictionId: string;
  history?: CaseDecision[];
  onSaved: () => Promise<void>;
}) {
  const [disposition, setDisposition] = useState<Disposition>("monitor");
  const [reason, setReason] = useState("");
  const [owner, setOwner] = useState("");
  const [followUpDay, setFollowUpDay] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function save() {
    if (!confirmed || !reason.trim() || (disposition === "intervene" && !owner.trim())) {
      setMessage("Cần xác nhận, nhập lý do và người phụ trách nếu chọn Can thiệp.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await requestJson(`/api/predictions/${encodeURIComponent(predictionId)}/case-decisions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          disposition,
          reason: reason.trim(),
          action_owner: disposition === "intervene" ? owner.trim() : null,
          follow_up_day: followUpDay.trim() || null,
        }),
      });
      setReason("");
      setConfirmed(false);
      await onSaved();
      setMessage("Đã lưu quyết định của cố vấn.");
    } catch (cause) {
      setMessage(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="decision-card">
      <h2>Xử lý hồ sơ</h2>
      <div className="decision-options">
        {([
          ["monitor", "Theo dõi", "Xem lại tình hình sau"],
          ["intervene", "Can thiệp", "Lập hành động hỗ trợ thủ công"],
          ["dismiss", "Đóng hồ sơ", "Chưa cần hành động thêm"],
        ] as const).map(([value, label, detail]) => (
          <button
            key={value}
            type="button"
            className={disposition === value ? "selected" : ""}
            onClick={() => setDisposition(value)}
          >
            <span>{disposition === value ? "●" : "○"}</span>
            <div>
              <b>{label}</b>
              <small>{detail}</small>
            </div>
          </button>
        ))}
      </div>
      <label className="field-label" htmlFor="decision-reason">
        Lý do *
      </label>
      <input
        className="field-input"
        id="decision-reason"
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
      {disposition === "intervene" && (
        <>
          <label className="field-label" htmlFor="decision-owner">
            Người phụ trách *
          </label>
          <input
            className="field-input"
            id="decision-owner"
            value={owner}
            onChange={(event) => setOwner(event.target.value)}
          />
        </>
      )}
      <label className="field-label" htmlFor="follow-up-day">
        Ngày theo dõi (nếu có)
      </label>
      <input
        className="field-input"
        id="follow-up-day"
        value={followUpDay}
        onChange={(event) => setFollowUpDay(event.target.value)}
        placeholder="Ví dụ: ngày 35 hoặc 2026-11-10"
      />
      <label className="confirmation">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(event) => setConfirmed(event.target.checked)}
        />{" "}
        Tôi xác nhận quyết định này
      </label>
      {message && (
        <p className="ui-message" role="status">
          {message}
        </p>
      )}
      <button
        className="primary full"
        type="button"
        disabled={busy || !confirmed}
        onClick={save}
      >
        {busy ? "Đang lưu…" : "Lưu quyết định"}
      </button>
    </section>
  );
}
