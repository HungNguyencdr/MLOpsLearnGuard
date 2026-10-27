# LearnGuard UI

Giao diện Next.js chính của LearnGuard. Các route trong `src/app/` gọi Flask qua Next.js route handlers; token API chỉ được đọc ở server.

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Backend cần chạy ở URL khai báo trong `.env.local`. Mở `http://localhost:3000`.

Component trong `src/components/` được chia thành `layout`, `overview`, `students`, `predictions`, `evidence`, `brief`, `cases`, `assistant` và `common`. Trợ lý AI hiện chỉ là màn giới thiệu vì backend chưa có API chat.
