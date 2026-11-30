# System audit — 30/11/2026

**Baseline: DEVELOPMENT ONLY / NOT VALIDATED FOR PRODUCTION.** Audit thực hiện trước khi thay đổi mã ứng dụng. Phạm vi mới: 20–30 máy trạm; không đồng nghĩa 30 inference đồng thời.

## Bằng chứng môi trường

- Git baseline: `553d16b`. Có 3 thay đổi chưa commit: README, documents/forms.py, template danh sách tài liệu; giữ nguyên ý định thay đổi.
- Snapshot mã nguồn trước sửa: `backups/before-phase1-20261130/source-with-paths.zip` (bị Git ignore), SHA-256 `abcb439f0784dc12eaa553ea7d39eebde1db178202d8411969be8cbf24d6b811`. Đây là backup source, **không phải backup database**. Không chạy migration trên database đang dùng.
- Python venv 3.12.8; Django 5.2.18; PostgreSQL server/binary 17.11. Kết nối database chỉ đọc metadata thành công; role hiện tại không superuser, BYPASSRLS hoặc CREATEDB. Chưa chứng minh tách role sở hữu bảng/runtime.
- pgvector không có trong `pg_available_extensions`. Không có RAG, vector index hay endpoint retrieval để nghiệm thu.
- Ollama Python client 0.6.3. GET loopback `/api/version`, `/api/tags` thất bại URLError tại thời điểm audit; chưa kết luận server version/model đang phục vụ. Không tự bật app hoặc tải model.
- Tesseract không có trong PATH và vị trí mặc định. Hai OCR tests hiện có mock nhận dạng; không phải OCR tiếng Việt thật.
- CPU Intel Core i7-2760QM, 4 nhân/8 luồng. Windows 10 Pro 10.0.19045. RAM khả dụng hệ thống ~15.9 GiB, còn ~3.8 GiB lúc đo.
- Quadro 1000M: WMI báo 2 GiB VRAM, driver 10.18.13.5362; không đáp ứng nền GPU NVIDIA hiện tại được Ollama công bố. Chưa đo inference GPU.
- Ổ vật lý WDC WD3200BEKT 320 GB, HDD (không phải SSD); phân vùng E: ~49 GiB, còn ~10.4 GiB.
- Wi-Fi đang kết nối với link rate 144 Mbps; Ethernet disconnected. Link rate không phải thông lượng LAN đo thực tế.
- Baseline: `manage.py test --settings=webconfig.test_settings` **18/18 PASS**, 3.854 giây, SQLite memory và file tạm. Không chứng minh concurrency PostgreSQL.

## Rà soát mã nguồn

Đã đọc Python, template, migrations, command sync, requirements, URL, middleware và test suite. Modular monolith Django, template/CSS nội bộ, không CDN. Không REST API/DRF, worker queue, RLS, MFA, model registry, feedback hay fine-tuning.

| Mức | Phát hiện và bằng chứng | Hành động |
|---|---|---|
| P0 | Dashboard task/memory/home gọi SQL bảng chung không owner; update/delete theo ID không ACL | Thay web bằng ORM riêng có owner, kiểm tra mọi thao tác |
| P0 | Admin đăng ký ChatMessage/UploadedDocument mặc định, superuser xem mọi nội dung | Admin queryset theo owner, chặn đổi owner và ID trực tiếp |
| P0 | Settings và env mẫu có mật khẩu DB hardcode; SECRET_KEY fallback biết trước | Xóa mật khẩu mặc định, sinh key development không cố định; production phải fail closed |
| P1 | Dữ liệu task/memory cũ không có dấu vết owner | Giữ nguyên nguồn; cách ly bản sao, chỉ release với chứng cứ và quyền riêng |
| P1 | Không RLS, runtime có thể cần DDL do initialize trong HTTP | Bỏ DDL khỏi web, RLS transaction-local và role tách biệt |
| P1 | Login chưa throttle/audit/MFA; chưa có thu hồi phiên tập trung | Thực hiện security foundation và ghi rõ phần chưa nghiệm thu |
| P1 | OCR/parser đồng bộ trong HTTP, không sandbox toàn job | Chưa cho LAN; chuyển worker/parser sandbox ở phase phù hợp |
| P1 | Không HTTPS/production WSGI, secret/cookie/host chưa production | Phase 2 sau nghiệm thu Phase 1 |
| P1 | Không bằng chứng backup+restore, outbound isolation hoặc 30 máy trạm | Chặn production; không dùng kết quả unit test thay bằng chứng |
| P1 | Ollama không truy cập được, pgvector/OCR chưa sẵn sàng | Không tuyên bố AI/RAG/OCR thật đã hoàn thành |
| P2 | Form nhận [] là hợp lệ; limits chụp tại import trong khi help text lấy lúc tạo form | Regression tests rồi sửa một nguồn giới hạn |
| P2 | Dependencies khoảng version rộng, chưa lock/checksum và wheelhouse | Ghi inventory, chưa có gói offline kiểm chứng |
| P3 | Fine-tuning, reranker, lịch/nhắc việc, báo cáo, đa agent | Chưa thực hiện; không tạo menu giả |

## Thành phần kế thừa

Documents có SHA-256, giới hạn size/signature/Office/zip, file private UUID, ACL user/group và superuser không vượt ACL ở web, phiên bản, review/audit, download xác thực, sync allowlist không sửa nguồn. Chat web đã lọc history theo user và vô hiệu công cụ file/task/memory legacy. Các điều này phải được giữ và kiểm thử lại.

## Dependencies và giấy phép

Metadata các bản đang cài: Django 5.2.18 BSD-3-Clause; ollama 0.6.3 MIT; openpyxl 3.1.5 MIT; Pillow 13.0.0 MIT-CMU; psutil 7.2.2 BSD-3-Clause; psycopg/psycopg-binary 3.3.6 LGPL-3.0-only; pypdf 6.20.1 BSD-3-Clause; pypdfium2 5.14.0 BSD-3-Clause/Apache-2.0 và giấy phép dependencies; pytesseract 0.3.13 Apache-2.0; python-docx 1.2.0 MIT; python-dotenv 1.2.4 BSD-3-Clause. Đây là inventory metadata, chưa phải duyệt pháp lý hay SBOM đầy đủ các dependency gián tiếp.

## Quyết định và điều kiện chuyển phase

Kế thừa Django 5.2, không đổi Python hoặc framework. Triển khai Phase 1 trên database test riêng; không sửa schema/dữ liệu production. User/group Django đủ cho ACL tài liệu hiện tại; workspace/organization publishing sẽ cần policy riêng và không được mặc định mở cho cả công ty. Không thêm vector endpoint khi chưa có pgvector và model thật. Phase 2 chỉ được triển khai vận hành khi P0/P1 thuộc security foundation đạt; production vẫn cần nghiệm thu OCR, RAG, tải, HTTPS, backup/restore và offline.

Máy hiện tại phù hợp sửa mã và chạy kiểm thử giới hạn; chưa có bằng chứng đủ làm server AI phục vụ 20–30 máy. Không dùng mức 16 GB cho 1–5 người trong README cũ để cam kết tải mới.

## Nguồn kỹ thuật đã đối chiếu

- [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/): production WSGI, secrets, HTTPS và deploy checks.
- [PostgreSQL 17 RLS](https://www.postgresql.org/docs/17/ddl-rowsecurity.html): owner/superuser bypass, FORCE RLS, USING/WITH CHECK.
- [Ollama FAQ](https://docs.ollama.com/faq): context/concurrency tăng bộ nhớ; cần cấu hình offline riêng.
- [Ollama GPU support](https://docs.ollama.com/gpu): GPU/driver hỗ trợ.
- [Qwen3 4B](https://ollama.com/library/qwen3:4b): bản Q4_K_M ~2.5 GB trên đĩa; không phải tổng RAM inference.
- [pgvector](https://github.com/pgvector/pgvector): extension cần cài riêng, không chỉ pip package.

