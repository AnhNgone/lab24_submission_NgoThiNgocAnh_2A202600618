# NĐ13/2023 Compliance Checklist — MedViet AI Platform

## A. Data Localization
- [ ] Tất cả patient data lưu trên servers đặt tại Việt Nam
- [ ] Backup cũng phải ở trong lãnh thổ VN
- [ ] Log việc transfer data ra ngoài nếu có

## B. Explicit Consent
- [ ] Thu thập consent trước khi dùng data cho AI training
- [ ] Có mechanism để user rút consent (Right to Erasure)
- [ ] Lưu consent record với timestamp

## C. Breach Notification (72h)
- [ ] Có incident response plan
- [ ] Alert tự động khi phát hiện breach
- [ ] Quy trình báo cáo đến cơ quan có thẩm quyền trong 72h

## D. DPO Appointment
- [x] Đã bổ nhiệm Data Protection Officer
- [x] DPO có thể liên hệ tại: dpo@medviet.example.vn (placeholder — điền email/SĐT thật của DPO công ty trước khi nộp/triển khai thật)

## E. Technical Controls (mapping từ requirements)
| NĐ13 Requirement | Technical Control | Status | Owner |
|-----------------|-------------------|--------|-------|
| Data minimization | PII anonymization pipeline (Presidio) | ✅ Done | AI Team |
| Access control | RBAC (Casbin) + ABAC (OPA) | ✅ Done | Platform Team |
| Encryption | AES-256 at rest, TLS 1.3 in transit | ✅ Done (at rest) / 🚧 In Progress (TLS termination ở infra) | Infra Team |
| Audit logging | CloudTrail + API access logs | 🚧 In Progress | Platform Team |
| Breach detection | Anomaly monitoring (Prometheus) | 🚧 In Progress | Security Team |

## F. Technical solution cho các control còn "🚧 In Progress"

### Audit logging
- Thêm middleware FastAPI (`@app.middleware("http")`) ghi log mỗi request: timestamp, user/role (từ `get_current_user`), resource, action, status code, response time — ghi vào file JSON-lines hoặc gửi tới ELK/CloudWatch.
- Ghi log riêng mọi quyết định RBAC bị từ chối (403) trong `require_permission` để phục vụ điều tra truy cập trái phép.
- Lưu audit log tối thiểu 12 tháng (theo thông lệ ISO 27001 A.12.4), tách biệt quyền ghi/xoá log khỏi quyền admin ứng dụng (tránh tự xoá dấu vết).

### Breach detection
- Expose metrics qua `prometheus_client` (đã có service Prometheus trong `docker-compose.yml`): đếm số request 401/403 theo user/role, tốc độ gọi API bất thường (vd hơn N request/phút từ 1 token).
- Cấu hình alert rule trong Prometheus/Grafana: cảnh báo khi tỷ lệ 403 tăng đột biến (dấu hiệu dò quyền), hoặc khi endpoint `/api/patients/raw` được gọi bởi role không phải admin (lẽ ra phải luôn là 403, nếu có log 200 bất thường → khả năng bypass RBAC).
- Kết nối alert tới kênh on-call (Slack/email) để đảm bảo phát hiện trong khung 72h theo yêu cầu NĐ13 mục C.

### TLS in transit (phần Encryption còn thiếu)
- Terminate TLS 1.3 ở reverse proxy/load balancer (Nginx/Caddy) đặt trước FastAPI, chứng chỉ quản lý qua cert-manager hoặc Let's Encrypt, không expose uvicorn trực tiếp ra internet.
