import { AssistantContainer } from "@/components/assistant/AssistantContainer";

export default function AssistantPage() {
  return (
    <main className="assistant-workspace-page">
      <header className="assistant-top-bar">
        <div className="title-group">
          <h1>Trợ lý AI Cố vấn Học tập</h1>
        </div>
      </header>

      <AssistantContainer />
    </main>
  );
}
