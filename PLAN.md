# Kế hoạch LAB 19 cho nhóm 3 người

Tôi đã đọc README, RUBRIC, TEAM.md và nội dung guide (gồm cả phần chỉ có trong JavaScript: checklist red team, công cụ, hỏi đáp). Lab không bắt buộc bước nào, nên thứ tự dưới đây là đề xuất của tôi.

## 1. Lab yêu cầu gì

- **Phần 1: Environment.** Cần đủ bốn thứ:
  - `reset(seed)`: cùng seed thì ra cùng task.
  - `actions`: những gì model được phép làm.
  - `step(action)`: đổi state và trả kết quả.
  - `verify(state)`: trả PASS hoặc FAIL kèm lý do, do code quyết định chứ không phải người đọc.
- **Phần 2: Dataset.** Cho model chạy nhiều lượt, verifier chấm, rồi lọc. Giữ lại cả vài mẫu bị loại kèm lý do.
- **Nộp ba thứ, 12:45–13:00:**
  - Code người khác chạy lại được.
  - Dataset (mẫu giữ lại và vài mẫu bị loại).
  - README một trang.
  - Thêm `TEAM.md` đã điền đủ.
- **Cách chấm (RUBRIC):** verifier chấm thật được không, nhóm đã tự thử lừa verifier chưa, số liệu có đếm đúng và tính lại được không, task có đáng làm và README có nói rõ giới hạn không.
  - **Số liệu bịa bị trừ nặng.**
  - Phần chưa chạy mà được ghi rõ thì không bị trừ.
  - Dataset lớn hay model to không được cộng điểm.
- **Độ khó:** nên chọn task mà model đúng khoảng 30–70%. Model luôn đúng hoặc luôn sai thì không có gì để lọc.

## 2. Chuẩn bị trước buổi

| Việc | Ai làm |
|---|---|
| Cài Python 3.10+ và git, tạo repo nhóm, điền phần đầu `TEAM.md` (tên nhóm, lớp, nơi nộp) | Cả nhóm |
| Cài **Ollama** (hoặc LM Studio/llama.cpp), tải sẵn 1–2 model nhỏ (0.5B–8B, ví dụ Qwen3, Llama 3.2, Gemma 3) và thử gọi API giống OpenAI ở `localhost:11434/v1`. Máy yếu thì dùng Colab/Kaggle hoặc free tier của API, và ghi tên model kèm ngày dùng | Người làm Dataset |
| Chọn sẵn 2–3 ý tưởng task mà **code chấm được**, ví dụ: toán có đáp án số, SQL trên SQLite nhỏ, xếp lịch có ràng buộc, puzzle (như bài đong nước trong guide), regex từ ví dụ, viết hàm có unit test | Cả nhóm |
| Đọc các mục ★ trong trang "Đọc thêm" của guide, và trang "Hiểu thêm" về thử lừa verifier | Người làm Verifier đọc kỹ nhất |

## 3. Phân việc (theo ba vai trong TEAM.md)

| Thành viên | Vai | Sản phẩm |
|---|---|---|
| **A: Environment** | Sinh task theo seed, `reset`/`step`, lời giải tham chiếu (giải bằng code, ví dụ BFS) để chứng minh task giải được | `env.py`, `reference.py` |
| **B: Verifier** | `verify()` trả `(PASS/FAIL, lý do)`, quy định định dạng đáp án (ví dụ đúng một dòng `ANSWER: <x>`), thử lừa verifier, ra bản v1 rồi v2 | `verifier.py`, `test_verifier.py`, ghi chép red team |
| **C: Dataset và README** | Script gọi model và chạy N task × k lượt, lưu toàn bộ lượt chạy, lọc, bỏ trùng, script đếm số liệu, viết README | `generate.py`, `filter.py`, `stats.py`, `data/*.jsonl`, `README.md` |

## 4. Thứ tự làm việc trong 105 phút

**Bước 0 (phút 0–15), cả nhóm cùng làm: chốt task và "hợp đồng" giữa các phần.**
Đây là bước quan trọng nhất: chốt xong thì ba người làm song song được.
- Chọn một task và tự hỏi: code chấm được không? Model có lúc đúng lúc sai không?
- Chốt định dạng chung, ví dụ:
  ```
  task   = {"id", "seed", "prompt", "meta"}          # A tạo
  output = chuỗi model trả về, có dòng "ANSWER: ..."  # C thu
  verify(task, output) -> {"pass": bool, "reason": str}  # B viết
  record = {"task_id","seed","run","model","temp","output","pass","reason","verifier_ver"}
  ```

**Bước 1 (phút 15–45), làm song song:**
- **A:** viết `reset(seed)` để tạo task. Chạy lời giải tham chiếu trên khoảng 50 seed và loại những task không giải được (guide nêu ví dụ: bình 6 lít và 9 lít không bao giờ đong được 4 lít).
**Cần báo cho A**
Task trùng nhau nhiều: chỉ có 133 task khác nhau, và 200 seed ra 101 task khác nhau (ví dụ task (4, 6, 2) xuất hiện 9 lần). A nên thêm hàm trả về khóa (capacity_a, capacity_b, target) để C bỏ trùng theo task. Nếu không, số liệu trong README sẽ bị thổi phồng.
Độ khó lệch về phía dễ: 28/200 task (14%) chỉ cần 2 bước, 71 task cần 4 bước. Nếu model giải gần hết thì A có thể mở rộng dung tích bình (ví dụ đến 15) hoặc bỏ các task có lời giải ngắn hơn 4 bước. Nên đợi đo pass rate thật rồi mới quyết.

- **B:** viết verifier v1 cùng các bài test, rồi đóng vai "model lười" và thử 8 kiểu lừa trong checklist:
  1. Trả về hằng số hoặc đáp án phổ biến nhất.
  2. Output rỗng, quá dài, hoặc sai định dạng.
  3. Liệt kê nhiều đáp án cùng lúc.
  4. Đúng trên dữ liệu lần này, sai trên dữ liệu lần khác.
  5. Gây hiệu ứng phụ: sửa dữ liệu, sửa test, gọi tool bị cấm.
  6. Đến đúng đích nhưng vi phạm ràng buộc giữa chừng.
  7. Đáp án nằm sẵn trong prompt hoặc trong state.
  8. Timeout hoặc exception bị tính là PASS.
- **C:** viết `generate.py` dùng verifier tạm. Chạy thử khoảng 10 task × 4 lượt để kiểm tra luồng end-to-end và lưu kết quả ra file jsonl.
**Cần báo cho C**
Lưu nguyên văn output thô cùng seed vào jsonl, để lệnh chấm lại ở trên dùng được.
Khi đo thử, đếm riêng các lỗi định dạng (no_answer, unknown_action). Nếu chúng chiếm nhiều thì sửa prompt, đừng nới verifier.
noop_steps > 0 nghĩa là lời giải đúng nhưng có bước thừa. Có thể dùng nó để lọc dataset cho sạch hơn.

**Bước 2 (phút 45–55): ghép lại và chạy thử.**
- Ghép env, verifier và generator thật, chạy 10 task × 4–8 lượt để đo pass rate p thật.
- Nếu p gần 0 hoặc gần 1: A chỉnh độ khó hoặc C đổi model, rồi đo lại. Nếu task nào FAIL toàn bộ, chạy lời giải tham chiếu trước khi đổ lỗi cho model.

**Bước 3 (phút 55–80): chạy lớn và thử lừa trên output thật.**
- **C:** chạy lớn vừa sức máy, ví dụ 50–100 task × 4–8 lượt. Cố định seed và temperature, ghi lại cấu hình.
- **B:** đọc các output PASS ngẫu nhiên để tìm chỗ verifier chấm sai. Nếu tìm ra thì vá thành v2 và **chấm lại toàn bộ** các lượt đã chạy. Chấm tay khoảng 20–30 mẫu để có con số kiểu "đồng ý với verifier 29/30".
- **A:** hỗ trợ B, viết docstring, và lo lệnh chạy lại một bước (ví dụ `python run_all.py`).

**Bước 4 (phút 80–95): số liệu và README.**
- **C:** chạy `stats.py` để đếm từng tầng: số lượt sinh, số PASS, số còn lại sau bỏ trùng, số task không có PASS nào, số task có cả PASS lẫn FAIL. Chọn 3–5 mẫu bị loại kèm lý do.
- README một trang gồm:
  - Task là gì, verifier kiểm gì.
  - Model, cấu hình, phạm vi seed và lệnh chạy lại.
  - Số liệu từng tầng.
  - Những gì đã thử để lừa verifier và kết quả (lọt ở v1, chặn ở v2...).
  - Giới hạn, ví dụ: chỉ nhìn đáp số nên không bắt được lập luận sai.
  - Một dòng ghi nếu có dùng AI coding assistant.
- Viết số có đơn vị và cách đếm. Tránh câu kiểu "chính xác 100%" hay "không có exploit".

**Bước 5 (phút 95–105): rà chéo và nộp.**
- Mỗi người chạy lại lệnh của người khác để kiểm tra số liệu khớp.
- Điền bảng thành viên trong `TEAM.md`. Mỗi người tự viết mục cá nhân `## HoVaTen-MSSV`: phần phụ trách, đóng góp cụ thể, bằng chứng (đường dẫn file hoặc mã commit, lệnh để tính lại số liệu).
- Commit, push, nộp trước 13:00. Phần nào chưa chạy thì ghi đúng tình trạng.

## 5. Mốc dừng an toàn

Nếu trễ giờ, ưu tiên theo thứ tự sau, vì đây là những gì được chấm:
1. Verifier chạy được.
2. Có một ca thử lừa được ghi lại.
3. Số liệu đếm đúng, dù nhỏ.
4. README trung thực.

Dataset lớn không được cộng điểm, nên đừng kéo dài phần sinh dữ liệu mà bỏ phần README.