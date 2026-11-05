import { AssistantContainer } from "@/components/assistant/AssistantContainer";

export default function AssistantPage() {
  return (
    <main className="assistant-workspace-page">
      <header className="assistant-top-bar">
        <div className="title-group">
          <div className="eyebrow">HỆ THỐNG HỖ TRỢ QUYẾT ĐỊNH · AI COPILOT</div>
          <h1>Trợ lý AI Cố vấn Học tập</h1>
          <p>
            Tra cứu và giải thích các yếu tố đóng góp vào dự báo rủi ro sinh viên theo mốc cắt Cutoff Ngày 27.
          </p>
        </div>
        <div className="differentiator-pill">
          <span>🛡️</span>
          <span>Công cụ Cố vấn (Không nhắn tin sinh viên)</span>
        </div>
      </header>

      <AssistantContainer />
    </main>
  );
}
