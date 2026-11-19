# Tiến độ Personal Work Agent — 30/10/2026

## Khảo sát

Đã đọc mã Python, migration, template và requirements trước khi sửa. Django 5.2.18 chạy trên Python **3.12.8**, khác mô tả 3.11. PostgreSQL có cài đặt major 17, chưa xác minh minor version. Module cũ chỉ lưu tên/người tải; không có OCR, phiên bản, phê duyệt, RAG hay tests. Task/memory dùng bảng SQL chung. Giao diện dùng CSS local.

## Đã triển khai và kiểm thử

- Upload tối đa 10 tệp/lần, 10 MB/tệp; whitelist, kiểm tra chữ ký PDF/ảnh, cấu trúc Office, giới hạn giải nén và từ chối macro/đối tượng nhúng Office.
- SHA-256, trùng theo chủ sở hữu, bản gốc bất biến, phiên bản tăng dần.
- Parser thật: TXT UTF-8, PDF text, DOCX, XLSX. DOCX/TXT không giả lập số trang in; XLSX ghi tên sheet.
- Giao diện tiếng Việt: tìm tên/nội dung/danh mục, lọc định dạng/ngày/người tải, metadata, phiên bản, sửa OCR, duyệt/loại bỏ.
- Quyền đọc theo user/group; chủ sở hữu quản lý. Superuser không vượt ACL module mới. Download xác thực; không phục vụ trực tiếp thư mục tệp. Audit các thao tác tài liệu.
- Command đồng bộ thư mục cấu hình, preview mặc định, không quét đệ quy, không theo symlink ra ngoài; thay đổi tạo phiên bản mới, không sửa/xóa nguồn. Chưa có scheduler.
- Chat web không được cấp công cụ legacy đọc file/task/memory chung. CLI giữ hành vi một người dùng tin cậy.
- Bỏ mật khẩu PostgreSQL hardcode. Git bỏ qua tài liệu riêng, backup, log và cấu hình bí mật.

## Kiểm thử

Từ thư mục chứa manage.py:

```powershell
..\venv\Scripts\python.exe manage.py check
..\venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=webconfig.test_settings
..\venv\Scripts\python.exe manage.py test --settings=webconfig.test_settings
```

Kết quả: system check đạt, không thiếu migration, **16 tests đạt** trên SQLite trong bộ nhớ và tệp tạm. Có parser thật, trùng/size/định dạng lỗi, phiên bản, review, cách ly tài khoản/superuser, nhóm, thu hồi, download ẩn danh, CSRF, đồng bộ và bộ lọc. Fixtures chỉ là dữ liệu kiểm thử. Chưa xác minh PostgreSQL/concurrency thực tế.

## Đã viết nhưng chưa nghiệm thu

OCR ảnh/PDF scan dùng Pillow, pytesseract, Tesseract `vie+eng`, pypdfium2; có grayscale, EXIF orientation, autocontrast, timeout OCR và trạng thái lỗi. Đã cài thư viện Python. Test OCR **mock kết quả nhận dạng**: chỉ chứng minh luồng xử lý/render/lưu trang, không chứng minh chất lượng tiếng Việt. Chưa có deskew/khử nhiễu chuyên sâu.

Chưa tìm thấy Tesseract trong PATH hoặc vị trí mặc định. Cần bộ cài offline tin cậy cùng `vie.traineddata`, `eng.traineddata`, hoặc đường dẫn tới bản đã cài, và scan thực tế được phép dùng để nghiệm thu.

PostgreSQL trả `fe_sendauth: no password supplied`. Cần cấu hình `PGPASSWORD` qua môi trường hoặc `.env` local, không gửi mật khẩu vào hội thoại. Chưa chạy migrate database thật vì thiếu xác thực và backup đã xác minh.

Ollama local inventory có `qwen3:4b`, `qwen2.5:1.5b`, `nomic-embed-text:latest`. Chưa đo chất lượng embedding/hỏi đáp. Lệnh inventory kích hoạt ứng dụng Ollama, log có updater; chưa xác minh offline hoặc outbound.

## Schema và migration

[Models](documents/models.py): `Document` giữ metadata; `DocumentVersion` giữ bản gốc/hash/type/size/trạng thái riêng từng phiên bản; `DocumentPage` giữ nội dung OCR để review trước chunking; `DocumentPermission` giữ quyền đọc; `DocumentAuditLog` giữ audit; `DocumentImport` ánh xạ nguồn đồng bộ. Chunk/embedding để Phase 2. Chưa có đầy đủ vai trò Document Manager và phân loại bí mật.

[0001_initial](documents/migrations/0001_initial.py), [0002_documentimport](documents/migrations/0002_documentimport.py) chỉ tạo bảng/constraints, không thay bảng cũ. Đã áp dụng trong DB test, chưa áp dụng DB thật.

Trước migrate thật: sao lưu PostgreSQL bằng `pg_dump -Fc`, kiểm tra archive bằng `pg_restore --list`, thử phục hồi vào DB tách biệt; sao lưu workspace cũ và private_documents; xem `manage.py migrate --plan`, sau đó migrate trong cửa sổ bảo trì. Không xóa DB/migration cũ. Phục hồi cần cả DB và tệp cùng thời điểm; quy trình này chưa được thử thực tế.

## Tệp thay đổi

Tạo [documents/](documents/) gồm models/extraction/services/forms/views/urls/templates/migrations/command/tests, [test_settings.py](webconfig/test_settings.py) và báo cáo này.

Sửa [settings.py](webconfig/settings.py), [dashboard/urls.py](dashboard/urls.py), [dashboard/views.py](dashboard/views.py), [template cũ](dashboard/templates/dashboard/documents.html), [agent/core.py](agent/core.py), hai requirements, [.gitignore](../.gitignore), [README](README.md).

## Chạy Windows

1. Dùng venv hiện có. Triển khai offline cần wheelhouse nội bộ; không tự tải model lúc vận hành.
2. Cấu hình PGDATABASE, PGUSER, PGPASSWORD, PGHOST, PGPORT, DJANGO_SECRET_KEY bên ngoài mã; TESSERACT_CMD trỏ tới executable có vie+eng.
3. Hoàn thành backup/restore và xem migration plan rồi mới chạy `manage.py migrate`. Dùng tài khoản hiện có.
4. Phát triển local: `..\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000`, mở `/documents/`. Không dùng cấu hình này cho production LAN.
5. Cấu hình DOCUMENT_IMPORT_ROOTS bằng các đường dẫn được duyệt, ngăn cách bằng `;`. Preview: `manage.py sync_documents --root "E:\ApprovedDocuments" --owner ten_tai_khoan`; thêm `--apply` để ghi. Đây là đường dẫn ví dụ, phải cấu hình thực tế; không quét toàn ổ đĩa.
6. Danh sách cũ ở `/legacy-documents/`, dữ liệu/tệp cũ giữ nguyên. Chưa tự động chuyển; có thể tải lại bản gốc với đúng chủ sở hữu.

## Chưa triển khai và rủi ro

Phase 1 **chưa đạt nghiệm thu**: cần PostgreSQL và OCR tiếng Việt thật. Theo yêu cầu chưa chuyển Phase 2. RAG/chunk/embedding/citation, công cụ AI tài liệu, máy scan trực tiếp, hierarchy thư mục, đầy đủ vai trò và LAN production chưa hoàn thành.

Task/memory và tổng quan cũ vẫn dùng dữ liệu chung; không đưa ứng dụng hiện tại cho nhiều người dùng chưa tin cậy. ACL module mới không chứng minh toàn hệ thống an toàn nhiều người dùng. Chưa có audit đăng nhập/thất bại, antivirus chuyên dụng, parser worker sandbox, timeout toàn job, kiểm thử prompt injection hoặc tải lớn. Kiểm tra định dạng không thay antivirus. Xử lý đồng bộ có thể chậm; tìm nội dung `icontains` chưa có full-text index.

Chưa thay firewall, bind LAN, PostgreSQL listening hoặc cấu hình hệ điều hành. Chưa thử ngắt Internet, restart server, máy trạm, HTTPS, backup/restore thật. Phase 3 chỉ chuẩn bị sau Phase 1–2 đạt nghiệm thu; thay phạm vi mạng cần xác nhận riêng.

Bước tiếp theo: cấu hình PostgreSQL và backup đã xác minh; cài/xác định Tesseract vie+eng; nghiệm thu scan/tài liệu thật, rồi triển khai RAG lọc quyền trước retrieval và citation theo phiên bản/trang.
