# Personal Work Agent

Trợ lý công việc cá nhân chạy bằng Django, PostgreSQL và Ollama cục bộ. Hệ thống hỗ trợ quản lý tài liệu, OCR, chat, công việc và bộ nhớ riêng theo tài khoản.

> **Triển khai:** đã xây lớp cách ly dữ liệu, API theo session/CSRF, MFA cho admin, login throttling, thu hồi phiên và PostgreSQL RLS. Bộ test PostgreSQL tạm đã đạt 44/44. Chưa migrate database thật, thiết lập HTTPS/firewall/service production, diễn tập backup/restore hoặc benchmark 20–30 máy trạm. Chỉ dựng staging/pilot sau khi làm theo [hướng dẫn LAN](../docs/LAN_DEPLOYMENT.md); chưa coi máy chủ production.

## Cài thử trên máy phát triển

1. Cài Python 3.12, PostgreSQL 17, Ollama và Tesseract OCR có dữ liệu `vie` và `eng`.
2. Tạo môi trường và cài dependencies trong PowerShell:

   ```powershell
   cd E:\Project\personal_work_agent\personal_work_agent
   ..\venv\Scripts\Activate.ps1
   pip install -r ..\requirements.txt
   Copy-Item .env.example .env
   ```

3. Điền database/user/password trong `.env`. Máy phát triển dùng `DJANGO_DEBUG=1`; không dùng giá trị này khi phục vụ LAN. Cấu hình thêm `TESSERACT_CMD` nếu `tesseract.exe` không có trong PATH.
4. Với PostgreSQL thật, sao lưu trước migration. Làm theo phần tách `agent_owner`/`agent_runtime` trong hướng dẫn LAN; không chạy app bằng owner.
5. Chạy test cô lập SQLite:

   ```powershell
   ..\venv\Scripts\python.exe manage.py test --settings=webconfig.test_settings
   ```

## Cách dùng

- **Người dùng:** đăng nhập bằng tài khoản riêng; task, memory, chat và lịch sử riêng theo tài khoản. Trong Quản lý tài liệu, tải tối đa 10 tệp/lượt và 10 MB/tệp; OCR/trích xuất được đưa vào trạng thái chờ kiểm tra trước khi phê duyệt.
- **Admin:** tạo người dùng/nhóm tại `/admin/`. Admin hạ tầng không được xem chat riêng hay vượt quyền đọc tài liệu của chủ sở hữu. Tài khoản staff/superuser bắt buộc MFA TOTP. Thao tác enrollment phải thực hiện tại console server tin cậy.
- **Dữ liệu cũ:** task/memory legacy không có chủ sở hữu đáng tin nên được cách ly, không tự chia cho mọi user. Chỉ reviewer có quyền mới được chuyển bản sao có chứng cứ và audit.
- **OCR/AI:** Tesseract `vie+eng` và Ollama/model phải được cài/sẵn sàng trên server. Tài liệu không được gửi đến dịch vụ bên ngoài. Chưa có benchmark tải cho inference đồng thời.

## Cấu hình máy chủ LAN

Đối với **20–30 máy trạm**, mức mua sắm khởi điểm đề xuất là CPU 8 nhân/16 luồng hiện đại, RAM 64 GB, NVMe 1 TB, Ethernet 1 Gbps, UPS và hệ điều hành còn nhận bản vá. Nếu giới hạn tải ở 1–2 lượt chat AI đồng thời, pilot có thể bắt đầu từ 6 nhân, 32 GB RAM, SSD 500 GB; cần đo lại OCR/chat trên tài liệu thật. GPU tương thích Ollama với VRAM 8 GB trở lên giúp inference nhưng không bắt buộc; model lớn hơn hoặc nhiều request đồng thời cần benchmark và RAM/VRAM bổ sung.

Máy đã kiểm tra hiện tại **không đạt**: i7-2760QM 4 nhân/8 luồng, RAM 16 GB với khoảng 3.8 GB khả dụng, HDD 320 GB, phân vùng E: chỉ còn khoảng 10.4 GB, Quadro 1000M 2 GB với driver cũ và Windows 10 Pro. Windows 10 Home/Pro hết hỗ trợ bảo mật từ 14/10/2025. Hãy dùng server mới, hệ điều hành còn hỗ trợ, SSD/NVMe và đủ dung lượng cho model, tài liệu, database và bản sao lưu.

**Không mở `runserver` ra mạng LAN.** Production cần Waitress sau reverse proxy HTTPS, firewall chỉ cho subnet công ty, secret/host/CSRF/cookie secure đúng hostname và test backup/restore. Các bước cài đặt, cấp quyền PostgreSQL, chạy migration, MFA, kiểm tra RLS, TLS và checklist pilot nằm ở [docs/LAN_DEPLOYMENT.md](../docs/LAN_DEPLOYMENT.md). Nhật ký audit/đánh giá bảo mật nằm ở [docs/SYSTEM_AUDIT.md](../docs/SYSTEM_AUDIT.md) và [docs/THREAT_MODEL.md](../docs/THREAT_MODEL.md).
