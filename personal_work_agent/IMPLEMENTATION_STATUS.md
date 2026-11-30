# Tiến độ triển khai Personal Work Agent

Cập nhật: 30/11/2026. Phạm vi làm tiếp theo là hoàn thiện lớp bảo vệ nhiều tài khoản và chuẩn bị pilot LAN 20–30 máy trạm. Nguồn audit ban đầu ở [SYSTEM_AUDIT](../docs/SYSTEM_AUDIT.md), threat model ở [THREAT_MODEL](../docs/THREAT_MODEL.md), vận hành ở [LAN_DEPLOYMENT](../docs/LAN_DEPLOYMENT.md).

## Đã triển khai

- Task, memory, dashboard, chat history, tools và API đọc/ghi theo user đăng nhập; kiểm tra owner ở service, không nhận owner ID từ request. Superuser không tự động xem task/memory/chat/tài liệu của người khác.
- RLS PostgreSQL transaction-local trên Task, UserMemory, UserPreference, ChatMessage và bảng UploadedDocument kế thừa. `FORCE ROW LEVEL SECURITY` đặt trong migration; runtime phải khác table owner, không superuser/BYPASSRLS và không được đọc bảng cách ly.
- Migration cách ly bản sao legacy task/memory; không tự đoán chủ sở hữu và không thay dữ liệu nguồn. Lệnh review mặc định preview, `--apply` cần reviewer permission, tài khoản owner hoạt động, evidence và audit.
- API JSON task/memory/history dùng Django session + CSRF, kiểm tra dữ liệu và chặn IDOR/owner spoof. HTML escape nội dung; response riêng có `no-store` và request ID.
- Login throttle database dùng chung qua nhiều Django processes, sự kiện login/logout/audit metadata, MFA TOTP bắt buộc cho staff/superuser và quyền review/audit, thu hồi session version. TOTP chỉ enroll tại console server; không đăng ký thiết bị bằng endpoint web.
- Không còn đăng ký ChatMessage/UploadedDocument trong Django admin. Admin vận hành tài khoản/nhóm và xem audit metadata theo permission; không có trang đọc chat riêng.
- Cấu hình production fail-closed cho secret/hosts/CSRF origin khi `DJANGO_DEBUG=0`, cookie Secure, proxy HTTPS tùy chọn; Waitress được thêm vào requirements. Hướng dẫn tạo role, migrate, check runtime, MFA, reverse proxy HTTPS và sizing LAN đã viết.
- Form tài liệu lấy giới hạn số tệp/kích thước từ settings hiện hành, từ chối form rỗng và đồng bộ nội dung trợ giúp. Giữ parser, ACL, versioning, review và download của Documents.

## Kiểm chứng

Chạy trong venv Python 3.12.8, Django 5.2.18, PostgreSQL 17.11:

- `manage.py test dashboard documents --settings=webconfig.test_settings`: **44/44 PASS** trên SQLite, gồm IDOR, superuser, API, MFA, session revoke, CSRF, XSS, legacy preview/release, limits và Documents. 5 test PostgreSQL được skip đúng vì backend là SQLite.
- `scripts/verify_postgres_isolation.py`: **44/44 PASS** trên PostgreSQL cluster tạm loopback, tạo role runtime không bypass RLS; bao gồm query ORM và SQL thô, default-deny, write check, không đổi actor, connection reuse giữa tài khoản, không sửa policy/đọc quarantine. Database ứng dụng thật không bị kết nối/ghi.
- `manage.py makemigrations --check --dry-run --settings=webconfig.test_settings`: không thiếu migration.
- Backup mã trước thay đổi được giữ trong `backups/`; đây không phải backup PostgreSQL hay tài liệu người dùng.

## Chưa nghiệm thu; chưa phục vụ LAN production

- **Không chạy migration lên database thật.** Mật khẩu truy dụng production/role tách owner-runtime, lịch bảo trì và backup/restore đã kiểm chứng chưa có. Chạy migrations chỉ sau khi DBA hoàn thành các bước trong [LAN_DEPLOYMENT](../docs/LAN_DEPLOYMENT.md).
- Chưa bật Waitress như Windows service/reverse proxy HTTPS, chưa cài certificate, chỉnh Windows Firewall, xác minh host/CSRF từ máy trạm hay diễn tập thu hồi account.
- Chưa có benchmark 20–30 browser session hoặc 1/2/5 chat AI đồng thời. Kích thước bảng, tần suất OCR, prompt/context và model quyết định cấu hình; đề xuất 8 nhân/16 luồng, RAM 64 GB, NVMe 1 TB cho server ban đầu. Đây là mức mua sắm/kiểm thử, không phải SLA.
- Ollama loopback không phản hồi tại thời điểm audit; không xác nhận model đang chạy hay chất lượng trả lời. Tesseract không tìm thấy; OCR integration tests dùng mock, chưa nghiệm thu tiếng Việt thật. Không có pgvector/RAG/citation/retrieval.
- Chỉ dashboard personal tables có database RLS; Documents mới hiện được cách ly bằng ACL/service/query tests ở ứng dụng, chưa có RLS tương đương trên Document/Version/Page/Permission. Trước khi cấp tài khoản DB để chạy truy vấn SQL không tin cậy hoặc worker độc lập cần thiết kế/thử RLS cho nhóm bảng Documents; runtime web không cung cấp SQL tùy ý.
- Parser/OCR và ingest chạy đồng bộ HTTP; chưa có queue, process/container sandbox, antivirus, per-user quota, circuit breaker hay tải kiểm soát cho inference. Không mở rộng pilot khi queue/latency/RAM chưa được đo.
- Chưa có rotate dependency có lock/hash/wheelhouse, SIEM, log rotation/retention, high availability, DR site hay kiểm tra outage/restart/offline. `check_runtime_security` chỉ là preflight DB, không thay kiểm toán production.
- Máy audit (i7-2760QM, RAM 16 GB với ~3.8 GB trống, HDD, 10.4 GB trống, Quadro 1000M 2 GB, Windows 10 Pro) **không đạt** cấu hình máy chủ. Windows 10 Home/Pro đã hết hỗ trợ 14/10/2025.

## Lệnh kiểm thử lại

```powershell
cd E:\Project\personal_work_agent\personal_work_agent
..\venv\Scripts\python.exe manage.py test dashboard documents --settings=webconfig.test_settings
..\venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=webconfig.test_settings
```

PostgreSQL acceptance suite phải chạy trên một cluster disposable theo `scripts/verify_postgres_isolation.py`; không trỏ runner đó vào database thật. Để xem quyền/owner/RLS của cấu hình triển khai sau khi migrate, kết nối bằng `agent_runtime` rồi chạy:

```powershell
..\venv\Scripts\python.exe manage.py check_runtime_security
```
