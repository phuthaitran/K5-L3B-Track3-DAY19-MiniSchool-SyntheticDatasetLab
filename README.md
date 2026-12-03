# LAB 19 · Dataset từ Environment Hai Bình Nước (Two-Jug Puzzle)

## 1. Task và Verifier

- **Task (`env.py`, `reference.py`):** Bài toán đong nước với 2 bình không vạch chia (`capacity_a` từ 4–9 L, `capacity_b` từ 5–10 L, `capacity_a != capacity_b`) sinh tất định theo `reset(seed)`. Mục tiêu là đạt đúng `target` lít trong bình A (luôn chia hết cho `gcd(capacity_a, capacity_b)` nên giải được; `reference.py` giải BFS kiểm chứng 50/50 seed `0..49` với tổng 330 bước).
- **Actions hợp lệ:** `fill_a`, `fill_b`, `empty_a`, `empty_b`, `pour_a_to_b`, `pour_b_to_a`.
- **Verifier (`verifier.py`, phiên bản `v1`):** Đọc raw output của model, bỏ khối `<think>...</think>`, trích xuất đúng **một** dòng bắt đầu bằng `ANSWER:` chứa chuỗi action phân cách bằng dấu phẩy, replay bằng `env.step()` trên `reset(seed)` chuẩn và kiểm tra `state["a"] == target`. Mọi ngoại lệ hoặc sai định dạng đều trả `pass: False` kèm `code` và `reason`.

## 2. Thử lừa Verifier (Red Team)

Đã kiểm thử bằng `test_verifier.py` (130 test cases PASS):
- **Định dạng & lách luật:** Output rỗng/không phải chuỗi (`empty_output`), quá 20.000 ký tự (`too_long`), thiếu `ANSWER:` hoặc viết thường `answer:` hoặc nằm giữa dòng (`no_answer`), liệt kê nhiều dòng `ANSWER:` để ăn may (`multiple_answers`), lặp lại dòng mẫu `ANSWER: action,action,...` (`unknown_action`), quá 40 action (`too_many_actions`).
- **Đáp án lười & sai trạng thái:** Đáp án hằng số (`fill_a`, `fill_b,pour_b_to_a`, ...) chỉ PASS nếu thực sự đạt `target` trên seed đó; đạt `target` giữa chừng rồi đổ đi vẫn FAIL (`wrong_final_state`); đong đúng `target` ở bình B thay vì bình A vẫn FAIL.
- **Sửa đề bài:** Sửa `meta`, `initial_state`, hoặc thiếu `seed` đều bị chặn (`bad_task`) vì verifier luôn dựng lại task chuẩn từ `reset(seed)`.

## 3. Lệnh chạy lại

```powershell
# 1. Kiểm chứng environment + lời giải tham chiếu (50 seeds) và bộ test (131 tests)
python reference.py
python -m pytest -q

# 2. Sinh dataset (cần OPENAI_API_KEY / endpoint OpenAI-compatible)
python generate.py --base-url https://generativelanguage.googleapis.com/v1beta/openai `
  --api-key $env:OPENAI_API_KEY --model gemini-3.5-flash-lite `
  --seeds 0:50 --runs 4 --temp 0.7 --max-tokens 1024 --workers 4 --out data/raw.jsonl

# 3. Chấm lại (nếu đổi verifier), lọc trùng và đếm lại toàn bộ số liệu
python verifier.py data/raw.jsonl --out data/scored.jsonl
python filter.py --in data/scored.jsonl --accepted data/accepted.jsonl --rejected data/rejected.jsonl --errors data/api_errors.jsonl
python stats.py --in data/scored.jsonl
```

`verifier.py` giữ nguyên các record `api_error` khi chấm lại; chúng không bị
đổi thành lỗi định dạng giả. Nếu máy có Ollama, có thể chạy hoàn toàn local
với `--base-url http://localhost:11434/v1 --model <model-local> --workers 1`.
Máy tạo dataset này không có Ollama/model local tại thời điểm rà soát, nên 75
lượt lỗi quota được giữ nguyên và không được thay bằng lời giải tham chiếu.

## 4. Cấu hình & Số liệu Dataset

- **Model & Cấu hình (chạy ngày 2026-12-03):** `gemini-3.5-flash-lite` qua Google AI Studio OpenAI-compatible API, `seeds = 0:50` (50 tasks), `runs = 4` lượt/task, `temp = 0.7`, `max_tokens = 1024`, `verifier_version = v1`.

| Tầng | Số lượng | Tỉ lệ / Ghi chú |
|---|---:|---|
| Tổng lượt sinh (`total_runs`) | 200 lượt | 50 tasks × 4 lượt (`data/raw.jsonl`) |
| Số lượt PASS (`pass_runs`) | 91 lượt | 45.5% (`pass_rate = 0.455`) |
| Giữ lại sau bỏ trùng (`kept_after_dedup`) | 37 mẫu | Bỏ các PASS trùng theo `(capacity_a, capacity_b, target, actions)` (`data/accepted.jsonl`) |
| Số lượt bị loại / lỗi | 34 FAIL verifier + 54 trùng + 75 API errors | `data/rejected.jsonl` có 88 dòng (34 FAIL + 54 duplicate PASS); `data/api_errors.jsonl` có 75 lỗi gọi API |
| Phân bố theo task nội dung (41 tasks) | 17 mixed / 15 all-PASS / 2 all-FAIL / 7 chỉ có API error | Task được nhóm theo `(capacity_a, capacity_b, target)`; 34 task có ít nhất một lượt model được đánh giá |

- **Mẫu FAIL/lỗi tiêu biểu (từ `stats.py --in data/raw.jsonl`):**
  1. `jug-1` (seed 1, run 1) — `unknown_action`: `unknown action(s): 'pour_b_to'` (model cắt dở tên action).
  2. `jug-3` (seed 3, run 0) — `wrong_final_state`: `jug A ends with 5 L, target is 2 L`.
  3. `jug-6` (seed 6, run 1) — `no_answer`: `no line starting with 'ANSWER:'` (model giải thích dài hết 1024 tokens trước khi viết dòng `ANSWER:`).
  4. `jug-4` (seed 4, run 1) — `api_error`: `HTTP 429` được tách riêng trong `data/api_errors.jsonl`, không tính là model bị verifier loại.

## 5. Giới hạn đã biết

- Verifier chỉ kiểm tra chuỗi `actions` ở dòng `ANSWER:` và trạng thái cuối ở bình A, không kiểm tra lập luận tự nhiên trong phần giải thích trước `ANSWER:`.
- Lời giải dài hơn tối ưu hoặc có bước thừa vô tác dụng (`noop_steps`, ví dụ `empty_a` khi bình A đang rỗng) vẫn được tính `PASS` miễn không vượt quá `MAX_ACTIONS = 40`.
- Trong 200 lượt chạy có 75 lượt `api_error` (chủ yếu HTTP 429/503 do rate limit free tier khi chạy 4 luồng); có thể chạy lại bằng local Ollama hoặc `--workers 1 --sleep 2`. Không dùng `reference.py` để thay output model vì như vậy sẽ làm sai provenance của dataset.
- Chưa thực hiện bước chấm tay (human agreement) trên mẫu PASS thật.

---
*Ghi chú: Có sử dụng AI coding assistant trong quá trình hoàn thiện script pipeline (`generate.py`, `filter.py`, `stats.py`, `test_pipeline.py`) và soạn `README.md`.*
