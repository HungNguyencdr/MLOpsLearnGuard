import { Icon } from "@/components/common/Icon";

export function AssistantPlaceholder() {
  return <main className="assistant-page"><header className="page-head"><div><div className="eyebrow">THỬ NGHIỆM · CHƯA KẾT NỐI API CHAT</div><h1>Trợ lý AI</h1><p>Không gian chuẩn bị câu hỏi; chưa phải nguồn dữ liệu đã xác thực.</p></div></header>
    <div className="assistant-shell"><div className="assistant-empty"><div className="ai-orb"><Icon name="spark" size={30} /></div><h2>Trợ lý AI chưa khả dụng</h2><p>Backend hiện chưa có API chat chính thức. Giao diện này không tạo câu trả lời, nguồn hoặc quyết định giả.</p><div className="guardrails"><span>Không tự động hành động</span><span>Không thay bằng chứng</span><span>Cố vấn luôn xác nhận</span></div></div><div className="chat-input"><textarea disabled aria-label="Chat chưa khả dụng" placeholder="Chức năng chat sẽ mở khi backend có API chính thức…" /><button disabled aria-label="Gửi câu hỏi"><Icon name="send" /></button></div></div>
  </main>;
}
