# Triển khai LAN cho 20–30 máy trạm

**Trạng thái:** đã triển khai lớp cách ly task/memory/chat, MFA quản trị, giới hạn đăng nhập, API session/CSRF, và RLS cho bảng cá nhân; đã chạy bộ PostgreSQL tạm với dữ liệu giả. Chưa chạy migration trên database thật, chưa cấu hình TLS/firewall/service Windows, chưa diễn tập backup/restore và chưa đo tải 20–30 máy. Hãy coi đây là gói sẵn sàng để dựng pilot có kiểm soát, chưa phải xác nhận production.

## Cấu hình server đề xuất

Số máy trạm không đồng nghĩa số người chat AI đồng thời. Chốt cấu hình theo số request AI/OCR đồng thời, kích thước tài liệu và thời gian phản hồi mong muốn.

| Mức triển khai | CPU | RAM | Đĩa | Ghi chú |
|---|---|---:|---|---|
| Pilot 20–30 tài khoản, tối đa 1–2 chat AI cùng lúc | 6 nhân hiện đại | 32 GB | SSD/NVMe 500 GB | Có thể dùng CPU để chạy model nhỏ; phản hồi có thể chậm. |
| Khuyến nghị 20–30 máy trạm, 3–5 chat AI/OCR cùng lúc | 8 nhân/16 luồng hiện đại | 64 GB | NVMe 1 TB | Dành đủ RAM cho Windows, PostgreSQL, Ollama, tài liệu và backup; đo lại theo model thực tế. |
| GPU tùy chọn | NVIDIA tương thích Ollama | VRAM 8 GB trở lên | — | Kiểm tra model/driver trước khi mua; GPU không thay cho RAM hệ thống. CPU-only vẫn chạy nhưng chậm hơn. |
| Mạng/nguồn | Ethernet 1 Gbps, IP cố định hoặc DHCP reservation, UPS | — | — | Mở từ subnet nội bộ cần thiết; không port-forward ra Internet. |

Model `qwen3:4b` Q4_K_M chiếm khoảng 2.5 GB trên đĩa; dung lượng này **không** phải toàn bộ RAM cần cho inference. Context dài, nhiều cuộc hội thoại đồng thời và OCR song song đều tăng RAM. Bắt đầu với 32 GB chỉ khi giới hạn 1–2 chat đồng thời; với 3–5 chat, dùng 64 GB làm cấu hình mua sắm ban đầu rồi chạy load test có prompt/tài liệu đại diện. Theo dõi RAM, VRAM, CPU, hàng đợi, p95 thời gian trả lời, lỗi timeout và dung lượng đĩa.

### Máy đang được kiểm tra

Máy hiện tại có Core i7-2760QM (4 nhân/8 luồng), RAM 16 GB (chỉ còn khoảng 3.8 GB khả dụng lúc đo), HDD 320 GB, phân vùng E: còn khoảng 10.4 GB, Quadro 1000M 2 GB với driver cũ và Windows 10 Pro build 19045. **Không đạt cấu hình pilot**: thiếu SSD/dung lượng và RAM khả dụng, GPU không phù hợp, hiệu năng CPU cũ. Windows 10 Home/Pro đã hết hỗ trợ bảo mật ngày 14/10/2025; không dùng làm máy chủ LAN năm 2026 nếu chưa có chương trình ESU hợp lệ. Dùng phần cứng mới với hệ điều hành còn hỗ trợ.

## Cấu hình lần đầu

1. Cài Python 3.12, PostgreSQL 17, Ollama và Tesseract có `vie` + `eng`. Cài lên server có OS còn nhận bản vá. Giữ model/OCR/parser trên server; máy trạm chỉ cần trình duyệt.
2. Tạo môi trường Python và cài requirements:

   ```powershell
   cd E:\Project\personal_work_agent\personal_work_agent
   ..\venv\Scripts\Activate.ps1
   pip install -r ..\requirements.txt
   Copy-Item .env.example .env
   ```

3. Tạo PostgreSQL login khác nhau cho migration/schema owner (`agent_owner`) và runtime (`agent_runtime`). Cả hai phải `NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE`; database mới thuộc owner. Đặt password bằng pgAdmin/credential manager, không ghi vào script hoặc Git. Với database hiện hữu, không đổi owner của bảng cũ một cách tùy tiện: dùng chính role hiện sở hữu các bảng Django làm migration owner, hoặc nhờ DBA chuyển quyền sở hữu/grant cần thiết sau khi đã backup. Migration 0003 phải được đọc `tasks`/`memories` để cách ly bản sao. Runtime không được sở hữu bảng, tạo bảng, đọc `dashboard_legacyrecord` hay đọc bảng legacy `tasks`/`memories`.

   Trong pgAdmin Query Tool, sau khi kết nối database bằng DBA, áp dụng quyền cho schema `public` (database cần được tạo trước). Với database hiện hữu, thay `agent_owner` trong `ALTER DEFAULT PRIVILEGES` bằng role thật sự sẽ chạy migration/tạo bảng:

   ```sql
   REVOKE CREATE ON SCHEMA public FROM PUBLIC;
   GRANT USAGE, CREATE ON SCHEMA public TO agent_owner;
   GRANT CONNECT ON DATABASE personal_agent_db TO agent_runtime;
   GRANT USAGE ON SCHEMA public TO agent_runtime;
   ALTER DEFAULT PRIVILEGES FOR ROLE agent_owner IN SCHEMA public
     GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO agent_runtime;
   ALTER DEFAULT PRIVILEGES FOR ROLE agent_owner IN SCHEMA public
     GRANT USAGE, SELECT ON SEQUENCES TO agent_runtime;
   ```

   Chạy những lệnh cấp quyền trong đúng database của ứng dụng. Tên DB/user có thể đổi, nhưng phải đổi nhất quán ở `.env`, PostgreSQL và các lệnh SQL.

4. Trong `.env`, đặt `PGUSER=agent_runtime`, password riêng, `PGHOST=127.0.0.1`, `DJANGO_DEBUG=0`, secret ngẫu nhiên riêng dài ít nhất 50 ký tự, `DJANGO_ALLOWED_HOSTS` là hostname/IP thực và `DJANGO_CSRF_TRUSTED_ORIGINS=https://<hostname>`. Tạo secret không in ra bằng:

   ```powershell
   ..\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

   Lưu giá trị trực tiếp vào kho secret của máy chủ, không đưa vào ticket, chat hoặc log. File `.env` chỉ đọc được bởi tài khoản dịch vụ.

5. Trước migration, sao lưu PostgreSQL bằng `pg_dump -Fc` và thư mục `private_documents`; xác minh archive bằng `pg_restore --list`, và thử restore vào database riêng. Xem kế hoạch migration. Tạm đặt `PGUSER`/`PGPASSWORD` bằng tài khoản table owner/migration owner trong phiên PowerShell hiện tại rồi chạy:

   ```powershell
   ..\venv\Scripts\python.exe manage.py migrate --plan
   ..\venv\Scripts\python.exe manage.py migrate
   ```

   Sau migration, cấp quyền runtime trên bảng/sequence đã tạo, thu hồi quyền vùng legacy/quarantine, rồi trả `.env`/Windows service về `agent_runtime`:

   ```sql
   GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO agent_runtime;
   GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO agent_runtime;
   REVOKE ALL ON dashboard_legacyrecord FROM agent_runtime;
   DO $$ BEGIN
     IF to_regclass('public.tasks') IS NOT NULL THEN
       EXECUTE 'REVOKE ALL ON public.tasks FROM agent_runtime';
     END IF;
     IF to_regclass('public.memories') IS NOT NULL THEN
       EXECUTE 'REVOKE ALL ON public.memories FROM agent_runtime';
     END IF;
   END $$;
   ```

   Khối `DO` bỏ qua bảng cũ không tồn tại. Không chạy migration bằng runtime role. Kiểm tra kết quả khi kết nối bằng runtime:

   ```powershell
   ..\venv\Scripts\python.exe manage.py check_runtime_security
   ```

   Nó phải kết thúc bằng `Runtime role/RLS checks passed`. Không cấp runtime quyền trên bảng quarantine để sửa lỗi lệnh review; thao tác `review_legacy` phải chạy thủ công với maintenance role, có reviewer và chứng cứ.

6. Tạo superuser, bật MFA ở console máy chủ:

   ```powershell
   ..\venv\Scripts\python.exe manage.py createsuperuser
   ..\venv\Scripts\python.exe manage.py enroll_totp --username <admin>
   ```

   Chỉ chủ tài khoản quét URI bằng ứng dụng TOTP offline và nhập mã xác nhận tại console tin cậy. Admin không đăng nhập được nếu chưa có MFA. Thử backup/restore trước khi mời người dùng.

## Chạy ứng dụng qua HTTPS

Không mở Django `runserver` ra LAN. Dùng Waitress sau reverse proxy HTTPS (IIS/ARR hoặc reverse proxy đã được tổ chức phê duyệt):

```powershell
..\venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 --threads=8 webconfig.wsgi:application
```

Proxy kết thúc TLS trên cổng 443, chuyển tiếp tới loopback `127.0.0.1:8000`, chỉ cho phép subnet LAN đã duyệt; không mở trực tiếp cổng 8000. Bật `DJANGO_TRUST_PROXY_SSL=1` chỉ khi proxy đáng tin cậy ghi đè `X-Forwarded-Proto` và không chuyển tiếp header do client gửi. Chỉ bật HSTS sau khi xác nhận HTTPS ổn định. Tắt DEBUG và chạy `manage.py check --deploy` với đúng cấu hình production trước khi phục vụ người dùng. `DJANGO_ALLOWED_HOSTS`, CSRF origin và cookie Secure cần khớp hostname/TLS thực tế.

Quản trị tạo tài khoản/nhóm trong `/admin/`; trạng thái staff không cấp quyền đọc tài liệu, chat, task hay memory của người khác. Admin hạ tầng không có trang đọc chat; audit chỉ lưu metadata, không lưu prompt/mật khẩu/token. Thu hồi toàn bộ phiên tài khoản bị lộ:

```powershell
..\venv\Scripts\python.exe manage.py revoke_sessions --username <user>
```

## Người dùng và giới hạn pilot

- Người dùng mở URL HTTPS trên trình duyệt, đăng nhập bằng tài khoản riêng. Không chia sẻ tài khoản.
- Task, memory, chat/API được lọc theo người dùng; dữ liệu cũ task/memory không được tự gán chủ sở hữu. Các hàng cũ được cách ly, chỉ release thủ công khi có bằng chứng.
- Tài liệu mới giữ ACL theo tài khoản/nhóm, phiên bản, trạng thái OCR cần duyệt. Giới hạn mặc định 10 tệp/lượt và 10 MB/tệp; chỉnh `.env`/settings để đổi.
- Chạy một máy staging/pilot trước; đo 20–30 phiên trình duyệt và 1/2/5 chat AI đồng thời. Chưa có job queue/parser sandbox hay benchmark inference. Chưa bật các máy trạm cho tải đồng thời cao.

## Tiêu chí trước khi chuyển production

- `check_runtime_security` đạt dưới tài khoản runtime và test PostgreSQL cách ly đạt.
- HTTPS, host/CSRF, Windows firewall, quyền file `.env` và thư mục media được kiểm tra từ máy trạm.
- Restore database + files đã diễn tập trên server khác; xác minh người dùng/tệp/phiên bản.
- OCR tiếng Việt được thử bằng tài liệu được phép; Ollama/model pin và load test có số liệu.
- Có giám sát disk/RAM/CPU, log xoay vòng, kế hoạch vá hệ điều hành/dependency và người chịu trách nhiệm backup.

## Căn cứ cấu hình

- [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) yêu cầu WSGI/ASGI production, secret/host/HTTPS và `check --deploy`; `runserver` không phải production server.
- [PostgreSQL 17 RLS](https://www.postgresql.org/docs/17/ddl-rowsecurity.html): owner thường bỏ qua RLS; `FORCE ROW LEVEL SECURITY` áp chính sách owner, nhưng superuser/BYPASSRLS vẫn bỏ qua.
- [Ollama GPU support](https://docs.ollama.com/gpu) và [Ollama FAQ](https://docs.ollama.com/faq): cần kiểm tra GPU/driver thực tế; memory tăng theo context và số yêu cầu song song.
- [Microsoft lifecycle](https://learn.microsoft.com/en-us/lifecycle/announcements/windows-10-end-of-support): Windows 10 Home/Pro kết thúc hỗ trợ 14/10/2025.
