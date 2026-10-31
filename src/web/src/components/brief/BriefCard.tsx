"use client";

import { useCallback, useEffect, useState } from "react";
import type { AdvisorBrief } from "@/lib/types";
import { ClientApiError, errorMessage, requestJson } from "@/lib/client";
import { Icon } from "@/components/common/Icon";
import { StatusBadge } from "@/components/StatusBadge";

export function BriefCard({
  predictionId,
  onSelectEvidence,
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
  const [showOriginal, setShowOriginal] = useState(false);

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
              <h2>Advisor Brief</h2>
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
            <h2>Advisor Brief</h2>
            <small>
              {brief?.status === "BRIEF_FALLBACK"
                ? "Mẫu quy tắc dự phòng"
                : "Bản tóm tắt hỗ trợ cố vấn ra quyết định"}
            </small>
          </div>
        </div>
        <StatusBadge tone={brief?.status === "BRIEF_FALLBACK" ? "info" : "neutral"}>
          {brief?.status || "Chưa tạo"}
        </StatusBadge>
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
            {busy ? "Đang tạo…" : "Tạo Advisor Brief"}
          </button>
        </div>
      ) : (
        <>
          {brief.status === "BRIEF_FALLBACK" && (
            <div className="fallback-note">
              <b>BRIEF_FALLBACK</b>
              Nội dung được tạo từ mẫu quy tắc dự phòng, cần cố vấn đối chiếu kỹ với bằng chứng thực tế.
            </div>
          )}

          {/* Revised vs Original Summary Display */}
          <div style={{ margin: "12px 0" }}>
            {brief.revised_text ? (
              <div
                style={{
                  background: "rgba(16, 185, 129, 0.05)",
                  border: "1px solid rgba(16, 185, 129, 0.25)",
                  borderRadius: "8px",
                  padding: "12px 14px",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: "6px",
                  }}
                >
                  <span
                    style={{
                      fontSize: "11px",
                      fontWeight: 700,
                      color: "var(--green, #059669)",
                      textTransform: "uppercase",
                      letterSpacing: "0.5px",
                    }}
                  >
                    ✓ Bản tóm tắt đã được cố vấn hiệu chỉnh
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowOriginal(!showOriginal)}
                    style={{
                      background: "none",
                      border: "none",
                      color: "var(--accent, #2563eb)",
                      fontSize: "12px",
                      cursor: "pointer",
                      textDecoration: "underline",
                      padding: 0,
                    }}
                  >
                    {showOriginal ? "Ẩn bản gốc" : "Xem bản gốc trước khi sửa"}
                  </button>
                </div>
                <p className="brief-summary" style={{ margin: 0, fontWeight: 500 }}>
                  {brief.revised_text}
                </p>

                {showOriginal && (
                  <div
                    style={{
                      marginTop: "10px",
                      paddingTop: "8px",
                      borderTop: "1px dashed rgba(0,0,0,0.1)",
                      fontSize: "12px",
                      color: "var(--muted)",
                    }}
                  >
                    <b style={{ display: "block", marginBottom: "4px" }}>Bản tóm tắt ban đầu từ hệ thống:</b>
                    <p style={{ margin: 0, fontStyle: "italic" }}>{brief.summary}</p>
                  </div>
                )}
              </div>
            ) : (
              <p className="brief-summary">{brief.summary}</p>
            )}
          </div>

          {/* Observations with clickable citations */}
          {brief.observations.length > 0 && (
            <div className="brief-details">
              <b>Quan sát và bằng chứng liên quan</b>
              <ul>
                {brief.observations.map((item, index) => (
                  <li key={index} style={{ marginBottom: "6px" }}>
                    <span>{item.text} </span>
                    {item.evidence_refs && item.evidence_refs.length > 0 && (
                      <span style={{ display: "inline-flex", gap: "4px", marginLeft: "6px" }}>
                        {item.evidence_refs.map((ref) => (
                          <button
                            key={ref}
                            type="button"
                            onClick={() => onSelectEvidence?.(ref)}
                            title={`Nhấp để mở chi tiết bằng chứng ${ref}`}
                            aria-label={`Mở bằng chứng ${ref}`}
                            style={{
                              display: "inline-flex",
                              alignItems: "center",
                              padding: "2px 6px",
                              fontSize: "11px",
                              fontFamily: "var(--font-mono, monospace)",
                              background: "rgba(59, 130, 246, 0.1)",
                              color: "var(--accent, #2563eb)",
                              border: "1px solid rgba(59, 130, 246, 0.25)",
                              borderRadius: "4px",
                              cursor: "pointer",
                              fontWeight: 600,
                            }}
                          >
                            [{ref}]
                          </button>
                        ))}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {brief.uncertainties.length > 0 && (
            <div className="brief-details">
              <b>Yếu tố chưa chắc chắn</b>
              <ul>
                {brief.uncertainties.map((item, index) => (
                  <li key={index}>{item}</li>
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
                {brief.latest_review.actor_id && (
                  <small style={{ color: "var(--muted)" }}>Bởi: {brief.latest_review.actor_id}</small>
                )}
              </div>
              {brief.latest_review.reason && (
                <p style={{ margin: "4px 0 0 0", color: "var(--muted)", fontStyle: "italic" }}>
                  Lý do: {brief.latest_review.reason}
                </p>
              )}
            </div>
          )}

          {/* Review Action Controls */}
          {!finalReview ? (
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
          ) : (
            <div
              style={{
                marginTop: "12px",
                padding: "8px",
                background: "rgba(0,0,0,0.02)",
                borderRadius: "4px",
                fontSize: "12px",
                color: "var(--muted)",
                textAlign: "center",
              }}
            >
              Hồ sơ brief này đã được hoàn tất đánh giá ({brief.latest_review?.decision}).
            </div>
          )}
        </>
      )}
    </section>
  );
}
