import { AssistantContainer } from "@/components/assistant/AssistantContainer";

export default function AssistantPage() {
  return (
    <main className="p-4 sm:p-6 max-w-7xl mx-auto w-full">
      <header className="mb-4">
        <div className="eyebrow text-xs font-bold text-emerald-800 uppercase tracking-wider">
          HỆ THỐNG HỖ TRỢ QUYẾT ĐỊNH · AI COPILOT
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-1">
          Trợ lý AI Cố vấn Học tập
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 mt-1">
          Tra cứu, giải thích dự báo rủi ro sinh viên theo mốc cắt Cutoff Ngày 27 dựa trên bằng chứng OULAD và điểm SHAP.
        </p>
      </header>
      <AssistantContainer />
    </main>
  );
}
