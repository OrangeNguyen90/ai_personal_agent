# Threat model — Phase 0

## Tài sản và ranh giới

Tài liệu gốc, nội dung trích xuất, chat, memory, task, tài khoản, audit và backup là dữ liệu bảo vệ. Browser → Django session/CSRF → service/ORM → PostgreSQL/private storage. LLM và nội dung tài liệu không có quyền quyết định ACL. Runtime DB role không được là table owner/superuser/BYPASSRLS. Quản trị hạ tầng có khả năng truy cập vật lý/DB; ACL ứng dụng không phải bảo vệ khỏi root/DB superuser.

## Kịch bản cần chặn

1. A đoán ID của B ở HTML/API/admin/download.
2. Gửi owner/user_id/workspace_id giả; dùng tài khoản staff/superuser để vượt phạm vi.
3. Prompt injection yêu cầu tool đọc bảng/file chung hoặc nâng quyền.
4. Connection reuse giữ actor cũ; worker chạy với user bị khóa hoặc permission đã bị thu hồi.
5. Trang riêng bị browser/proxy cache; log chứa prompt, password hoặc token.
6. Hàng đợi/ingestion bị chiếm CPU/RAM; zip bomb, parser exploit, ảnh quá lớn.
7. Dữ liệu legacy không có owner bị chia sẻ toàn bộ sau migration.
8. Tài liệu bị thu hồi vẫn xuất hiện trong vector/cache.
9. Quyền quản trị tài khoản cho phép impersonation: cần MFA, audit và quản trị có phê duyệt trước pilot.

## Biện pháp ưu tiên

Owner từ request đã xác thực, deny mặc định; service dùng queryset theo actor; admin không bypass; ORM + PostgreSQL RLS là hai lớp. RLS actor là transaction-local và không truyền từ payload. Không cấp SQL/shell/file tùy ý cho web agent. Legacy không đọc qua HTTP hay agent. Mọi chuyển quyền phải có audit, không ghi nội dung nghiệp vụ. Test dữ liệu giả A/B gồm cả superuser, inactive, CSRF, IDOR và reuse context.

## Chưa được coi là đã bảo vệ

Parser sandbox, worker, vector retrieval, MFA, outbound firewall, HTTPS, chống DoS inference, encrypted backup/restore: phải kiểm chứng trong phase tương ứng. Không suy diễn từ SQLite hoặc mock LLM thành bằng chứng production.

