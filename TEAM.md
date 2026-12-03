# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): MiniSchool
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): https://github.com/phuthaitran/K5-L3B-Track3-DAY19-MiniSchool-SyntheticDatasetLab
- Task nhóm chọn: Hai bình nước có dung tích sinh theo seed; đo đúng lượng mục tiêu trong bình A bằng các thao tác đổ đầy, đổ hết và rót giữa bình.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên            | MSSV        | Vai                  |
| --: | -------------------- | ----------- | -------------------- |
|   1 | Đặng Khắc Hoàng Minh | 2A202604082 | A: Environment       |
|   2 | Trần Phú Thái        | 2A202604001 | B: Verifier          |
|   3 | Quách Ngọc Huy       | 2A202603956 | C: Dataset và README |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## DangKhacHoangMinh-2A202604082

### Phần việc phụ trách

Phần 1 — Environment: `env.py`, `reference.py`.

### Đóng góp cụ thể

- Cài đặt `reset(seed)` để sinh task đong nước hai bình có thể tái lập theo seed; task gồm prompt, metadata, trạng thái đầu và danh sách action.
- Cài đặt sáu action (`fill_a`, `fill_b`, `empty_a`, `empty_b`, `pour_a_to_b`, `pour_b_to_a`), `step()` để cập nhật state, và `is_goal()` để xác định bình A đạt đúng lượng mục tiêu.
- Viết bộ giải tham chiếu BFS tìm chuỗi action ngắn nhất, cùng hàm replay để kiểm tra trạng thái cuối.
- Chạy audit seed `0..49`: 50/50 task có lời giải tham chiếu, tổng cộng 330 action trong các lời giải.
- Thêm `task_key(task)` trả về `(capacity_a, capacity_b, target)` để nhận diện task trùng nội dung giữa các seed khi khử trùng dataset.
- Có dùng AI coding assistant để hỗ trợ viết `env.py`, `reference.py` và mục đóng góp này trong `TEAM.md`.

### Bằng chứng

- File: `env.py`, `reference.py`.
- Commit: `820d231` (environment và solver), `0745f71` (khóa khử trùng task).
- Lệnh chạy lại audit: `python reference.py` → `{"seeds_checked": 50, "solved": 50, "total_actions": 330}`.

## TranPhuThai-2A202604001

### Phần việc phụ trách

Phần 1 — Verifier: `verifier.py`, `test_verifier.py`, `review_sample.py`,
`data/manual_review.csv`; mục 2, 3 và các giới hạn liên quan đến verifier trong `README.md`.

### Đóng góp cụ thể

- **Verifier kiểm gì:** dựng lại task từ `reset(seed)` (không tin `meta` truyền vào), bỏ
  khối `<think>`, yêu cầu đúng một dòng `ANSWER:`, mỗi action phải nằm trong `ACTION_IDS`,
  tối đa 40 action, replay bằng `env.step` (exception → FAIL), PASS khi bình A cuối cùng có
  đúng `target`. Mỗi kết quả có `code` + `reason` + `verifier_version`.
- **Ca đã thử lừa (test):** output rỗng/quá dài, đáp án hằng số, liệt kê nhiều dòng
  `ANSWER:`, chép dòng mẫu trong prompt, sai chính tả action, đạt mục tiêu rồi đổ đi,
  đúng lượng ở bình B, sửa `meta`/`initial_state`, thiếu seed: tất cả bị chặn.
- **Chấm tay trên output thật:** 54 mẫu (20 PASS ngẫu nhiên seed 19 + 34 FAIL của v1).
  v1 đồng ý 52/54; 34/34 FAIL đúng là sai. 2 ca lệch (`jug-23` run 3, `jug-36` run 0)
  là verifier PASS lời giải `fill_a,pour_a_to_b,empty_b`, có bước thừa sau khi bình A
  đã đạt 1 L. Phân loại 34 FAIL: 14 do output bị cắt ở `max_tokens = 1024`, 0 lượt bị
  loại vì sai định dạng dòng đáp án.
- **Vá v1 → v2:** FAIL `steps_after_goal` khi còn action sau lần đầu bình A đạt `target`.
  Chấm lại 200 lượt: đúng 5 lượt đổi PASS → FAIL, còn lại giữ nguyên. Số mới: 86/125
  PASS (68.8%), 34 mẫu giữ sau bỏ trùng. Ghi rõ trong README là v2 chặt hơn prompt và
  độ đồng ý 54/54 của v2 không độc lập.
- Thêm `pass_rate_evaluated` vào `stats.py` (không tính lỗi API vào mẫu số).
- Có dùng AI coding assistant để viết `verifier.py`, `test_verifier.py`,
  `review_sample.py` và cập nhật README; phần chấm tay `human_pass` do mình tự chấm.

### Bằng chứng

- File: `verifier.py`, `test_verifier.py`, `review_sample.py`, `data/manual_review.csv`,
  `data/scored_v1.jsonl` (kết quả v1), `data/scored.jsonl` (kết quả v2).
- Commit: `a290a48` (verifier v1 + test), `a63ef53` (verifier v2, chấm tay, README).
- Lệnh tính lại:
  - `python -m pytest -q` → 183 passed (182 trong `test_verifier.py`).
  - `python review_sample.py score --csv data/manual_review.csv` → đồng ý 52/54 (v1).
  - `python verifier.py data/raw.jsonl --out data/scored.jsonl` rồi
    `python stats.py --in data/scored.jsonl` → 86 PASS, 39 FAIL, 75 `api_error`.
- Phần chưa làm: chưa có mẫu chấm tay mới, độc lập cho v2; chỉ một người chấm.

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
