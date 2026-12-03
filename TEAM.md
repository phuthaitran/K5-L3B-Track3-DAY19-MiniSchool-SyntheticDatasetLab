# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng):
- Lớp: `L3A` / `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được):
- Task nhóm chọn: Hai bình nước có dung tích sinh theo seed; đo đúng lượng mục tiêu trong bình A bằng các thao tác đổ đầy, đổ hết và rót giữa bình.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên            | MSSV        | Vai                  |
| --: | -------------------- | ----------- | -------------------- |
|   1 | Đặng Khắc Hoàng Minh |             | A: Environment       |
|   2 |                      |             |                      |
|   3 | Quách Ngọc Huy       | 2A202603956 | C: Dataset và README |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## QuachNgocHuy-2A202603956

### Phần việc phụ trách

Phần 2 — Dataset và README: `generate.py`, `filter.py`, `stats.py`,
`test_pipeline.py`, `data/*.jsonl`, `README.md`.

### Đóng góp cụ thể

Đã hoàn thiện pipeline sinh 200 lượt (50 seed × 4 run), chấm, bỏ trùng và
đếm số liệu: 91 PASS, 37 mẫu giữ lại theo task nội dung, 34 FAIL verifier, 54 bản PASS trùng và
75 API errors được tách riêng. Các lỗi verifier gồm 20 `wrong_final_state`,
12 `no_answer`, 2 `unknown_action`. Đã thêm test end-to-end và bảo toàn
`api_error` khi chấm lại.
Không thay 75 lượt lỗi bằng lời giải tham chiếu vì sẽ sai provenance; cần chạy
lại với local Ollama hoặc API còn quota nếu muốn lấp dữ liệu model thật.
Có dùng AI coding assistant để hoàn thiện pipeline và README.

### Bằng chứng

Đường dẫn: `generate.py`, `filter.py`, `stats.py`, `test_pipeline.py`,
`data/*.jsonl`. Lệnh tính lại: `python stats.py --in data/raw.jsonl`.
Kiểm thử hiện tại: `python -m pytest -q` → 131 passed. Phần chưa chạy: chưa
có local model trên máy rà soát; 75 lượt quota lỗi vẫn được ghi rõ trong
`README.md`.
