# LearnGuard UI

Giao diện Next.js chính của LearnGuard. Các route trong `src/app/` gọi Flask qua Next.js route handlers; token API chỉ được đọc ở server.

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Backend cần chạy ở URL khai báo trong `.env.local`. Mở `http://localhost:3000`.

Trong Docker Compose, backend mặc định dùng PostgreSQL. Host local có thể đặt `LEARNGUARD_DATABASE_URL` để trỏ tới PostgreSQL hoặc bỏ trống để dùng SQLite.

Local/development đặt `LEARNGUARD_AUTH_MODE=token`; `LEARNGUARD_API_TOKEN` là advisor token phía server và không được dùng biến `NEXT_PUBLIC_*`. Với người dùng tổ chức, đặt `LEARNGUARD_AUTH_MODE=oidc`, cấu hình issuer/client credentials, `AUTH_URL`, `LEARNGUARD_SESSION_SECRET` và scope/audience đã đăng ký. Auth.js giữ session cookie mã hóa `HttpOnly`, `Secure`, `SameSite=Lax`; API access token chỉ được giải mã và chuyển tiếp server-side tới Flask. Callback mặc định của provider `organization` là `/api/auth/callback/organization`. Backend xác minh token độc lập và ghi actor audit theo subject; provision/thu hồi subject qua API quản trị hoặc CLI bootstrap.

Component trong `src/components/` được chia thành `layout`, `overview`, `students`, `predictions`, `evidence`, `brief`, `cases`, `assistant` và `common`. Khu vực `/assistant` dùng API thread/messages; mọi câu trả lời cần gắn evidence và tuân thủ fallback policy đã cấu hình.
