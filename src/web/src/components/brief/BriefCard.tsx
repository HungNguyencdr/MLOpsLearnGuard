"use client";

import { useCallback, useEffect, useState } from "react";
import type { AdvisorBrief } from "@/lib/types";
import { ClientApiError, errorMessage, requestJson } from "@/lib/client";
import { formatObservation } from "@/lib/presentation";
import { Icon } from "@/components/common/Icon";
import { StatusBadge } from "@/components/StatusBadge";

export function BriefCard({
  predictionId,
}: {
  predictionId: string;
  onSelectEvidence?: (evidenceId: string) => void;
}) {
  const [brief, setBrief] = useState<AdvisorBrief | null>(null);
  const [loading, setLoading] = useState(true);
  const [editedText, setEditedText] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const result = await requestJson<AdvisorBrief>(
        `/api/predictions/${encodeURIComponent(predictionId)}/brief`
      );
      setBrief(result);
      setEditedText(result.revised_text || result.summary);
    } catch (cause) {
      if (cause instanceof ClientApiError && cause.status === 404) {
        setBrief(null);
      } else {
        setMessage(errorMessage(cause));
      }
    } finally {
      setLoading(false);
    }
  }, [predictionId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createBrief() {
    setBusy(true);
    setMessage("");
    try {
      await requestJson<AdvisorBrief>(
        `/api/predictions/${encodeURIComponent(predictionId)}/brief`,
        { method: "POST" }
      );
      await load();
      setMessage("Đã tạo brief. Hãy kiểm tra nội dung và bằng chứng trước khi duyệt.");
    } catch (cause) {
      setMessage(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function review(decision: "approve" | "edit" | "reject") {
    if (!brief) return;
    if (!reason.trim() || (decision === "edit" && !editedText.trim())) {
      setMessage("Cần nhập lý do đánh giá; khi chọn chỉnh sửa, cần nhập nội dung mới.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await requestJson(`/api/briefs/${encodeURIComponent(brief.brief_id)}/reviews`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          base_version: brief.version,
          decision,
          reason: reason.trim(),
          edited_text: decision === "edit" ? editedText.trim() : null,
        }),
      });
      setReason("");
      await load();
      setMessage("Đã lưu đánh giá của cố vấn thành công.");
    } catch (cause) {
      if (cause instanceof ClientApiError && cause.status === 409) {
        // Concurrency conflict: preserve user draft, refresh brief data
        const userDraft = editedText;
        await load();
        setEditedText(userDraft);
        setMessage(
          "Brief vừa được cập nhật ở phiên bản mới hơn. Bản nháp chỉnh sửa của bạn đã được giữ lại; vui lòng kiểm tra và gửi lại."
        );
      } else {
        setMessage(errorMessage(cause));
      }
    } finally {
      setBusy(false);
    }
  }

  const finalReview =
    brief?.latest_review?.decision === "approve" ||
    brief?.latest_review?.decision === "reject";

  if (loading && !brief) {
    return (
      <section className="brief-card">
        <div className="brief-head">
          <div>
            <span className="ai-mark">
              <Icon name="spark" size={16} />
            </span>
            <div>
              <h2>Bản tóm tắt dành cho cố vấn</h2>
              <small>Đang tải thông tin…</small>
            </div>
          </div>
        </div>
        <div className="empty-state" style={{ padding: "20px 0" }}>
          Đang tải dữ liệu tóm tắt cố vấn…
        </div>
      </section>
    );
  }

  return (
    <section className="brief-card">
      <div className="brief-head">
        <div>
          <span className="ai-mark">
            <Icon name="spark" size={16} />
          </span>
          <div>
            <h2>Bản tóm tắt dành cho cố vấn</h2>
          </div>
        </div>
        {brief?.status && brief.status !== "BRIEF_FALLBACK" && (
          <StatusBadge tone="neutral">
            {brief.status}
          </StatusBadge>
        )}
      </div>

      {message && (
        <p className="ui-message" role="status">
          {message}
        </p>
      )}

      {!brief ? (
        <div style={{ marginTop: "12px" }}>
          <p style={{ fontSize: "13px", color: "var(--muted)", marginBottom: "12px" }}>
            Chưa có tóm tắt tự động cho hồ sơ này. Cố vấn có thể tạo mới để xem xét các phát hiện chính.
          </p>
          <button className="primary" disabled={busy} onClick={createBrief}>
            {busy ? "Đang tạo…" : "Tạo bản tóm tắt dành cho cố vấn"}
          </button>
        </div>
      ) : (
        <>
          <div style={{ margin: "12px 0" }}>
            <p className="brief-summary">{brief.revised_text || brief.summary}</p>
          </div>

          {/* Observations */}
          {brief.observations.length > 0 && (
            <div className="brief-details">
              <b>Quan sát và bằng chứng liên quan</b>
              <ul>
                {brief.observations.map((item, index) => (
                  <li key={index} style={{ marginBottom: "6px" }}>
                    <span>{formatObservation(item.text)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {brief.suggested_support_options.length > 0 && (
            <div className="brief-details">
              <b>Hướng hỗ trợ đề xuất để cố vấn cân nhắc</b>
              <ul>
                {brief.suggested_support_options.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Review History Status */}
          {brief.latest_review && (
            <div
              style={{
                marginTop: "12px",
                padding: "8px 12px",
                background: "var(--surface-sunken, #f8fafc)",
                borderRadius: "6px",
                border: "1px solid var(--border-subtle, #e2e8f0)",
                fontSize: "12px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span>
                  <b>Trạng thái duyệt:</b>{" "}
                  <span style={{ textTransform: "uppercase", fontWeight: 700 }}>
                    {brief.latest_review.decision === "approve"
                      ? "Đã phê duyệt"
                      : brief.latest_review.decision === "reject"
                      ? "Đã từ chối"
                      : "Đã lưu chỉnh sửa"}
                  </span>{" "}
                  · Phiên bản <b>v{brief.version}</b>
                </span>
              </div>
              {brief.latest_review.reason && (
                <p style={{ margin: "4px 0 0 0", color: "var(--muted)", fontStyle: "italic" }}>
                  Lý do: {brief.latest_review.reason}
                </p>
              )}
            </div>
          )}

          {/* Review Action Controls */}
          {!finalReview && (
            <div style={{ marginTop: "14px" }}>
              <label className="field-label" htmlFor="brief-edit">
                Nội dung hiệu chỉnh (khi chọn &quot;Lưu chỉnh sửa&quot;)
              </label>
              <textarea
                id="brief-edit"
                value={editedText}
                onChange={(event) => setEditedText(event.target.value)}
                rows={3}
                placeholder="Nhập nội dung tóm tắt đã được hiệu chỉnh bởi cố vấn…"
              />

              <label className="field-label" htmlFor="brief-reason" style={{ marginTop: "8px" }}>
                Lý do đánh giá <span style={{ color: "var(--red)" }}>*</span>
              </label>
              <input
                className="field-input"
                id="brief-reason"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Ví dụ: Đã đối chiếu điểm VLE và bài nộp thực tế…"
              />

              <div className="brief-actions" style={{ marginTop: "12px" }}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => review("reject")}
                  title="Từ chối bản tóm tắt này"
                >
                  Từ chối
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => review("edit")}
                  title="Lưu lại nội dung đã chỉnh sửa"
                >
                  Lưu chỉnh sửa
                </button>
                <button
                  type="button"
                  className="primary"
                  disabled={busy}
                  onClick={() => review("approve")}
                  title="Phê duyệt bản tóm tắt"
                >
                  Duyệt brief
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
