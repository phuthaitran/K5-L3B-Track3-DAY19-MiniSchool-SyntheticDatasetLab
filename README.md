# LAB 19 · Dataset từ Environment Hai Bình Nước (Two-Jug Puzzle)

## 1. Task và Verifier

- **Task (`env.py`, `reference.py`):** Bài toán đong nước với 2 bình không vạch chia (`capacity_a` từ 4–9 L, `capacity_b` từ 5–10 L, `capacity_a != capacity_b`) sinh tất định theo `reset(seed)`. Mục tiêu là đạt đúng `target` lít trong bình A (luôn chia hết cho `gcd(capacity_a, capacity_b)` nên giải được; `reference.py` giải BFS kiểm chứng 50/50 seed `0..49` với tổng 330 bước).
- **Actions hợp lệ:** `fill_a`, `fill_b`, `empty_a`, `empty_b`, `pour_a_to_b`, `pour_b_to_a`.
- **Verifier (`verifier.py`, phiên bản `v2`):** Đọc raw output của model, bỏ khối `<think>...</think>`, trích xuất đúng **một** dòng bắt đầu bằng `ANSWER:` chứa chuỗi action phân cách bằng dấu phẩy, replay bằng `env.step()` trên `reset(seed)` chuẩn và kiểm tra `state["a"] == target`. Từ `v2`, chuỗi action phải **dừng ngay khi bình A đạt `target` lần đầu**; còn action phía sau thì FAIL `steps_after_goal` (lý do ở mục 3). Mọi ngoại lệ hoặc sai định dạng đều trả `pass: False` kèm `code` và `reason`.

## 2. Thử lừa Verifier (Red Team) bằng test

`test_verifier.py` (182 test PASS) thử các ca cố tình lừa:
- **Định dạng & lách luật:** Output rỗng/không phải chuỗi (`empty_output`), quá 20.000 ký tự (`too_long`), thiếu `ANSWER:` hoặc viết thường `answer:` hoặc nằm giữa dòng (`no_answer`), liệt kê nhiều dòng `ANSWER:` để ăn may (`multiple_answers`), lặp lại dòng mẫu `ANSWER: action,action,...` (`unknown_action`), quá 40 action (`too_many_actions`).
- **Đáp án lười & sai trạng thái:** Đáp án hằng số (`fill_a`, `fill_b,pour_b_to_a`, ...) chỉ PASS nếu thực sự đạt `target` trên seed đó; đạt `target` giữa chừng rồi đổ đi vẫn FAIL (`wrong_final_state`); đong đúng `target` ở bình B thay vì bình A vẫn FAIL.
- **Sửa đề bài:** Sửa `meta`, `initial_state`, hoặc thiếu `seed` đều bị chặn (`bad_task`) vì verifier luôn dựng lại task chuẩn từ `reset(seed)`.
- **Thêm ở v2:** đạt `target` rồi làm thêm bước (ví dụ `fill_a,pour_a_to_b,empty_b`), hoặc đạt rồi rời đi rồi đạt lại, đều FAIL `steps_after_goal`; lời giải BFS của 50 seed đều dừng đúng tại bước đạt mục tiêu.

## 3. Chấm tay trên output thật và vá verifier v1 → v2

- **Lấy mẫu (`review_sample.py`, seed 19):** 20 lượt PASS ngẫu nhiên + toàn bộ 34 lượt FAIL của v1 = 54 mẫu (`data/manual_review.csv`), bỏ qua lượt `api_error` vì không có output. Một thành viên (phụ trách verifier) chấm tay cột `human_pass`.
- **Kết quả v1:** đồng ý **52/54** (96.3%). 34/34 FAIL đều đúng là sai (không có mẫu tốt bị loại oan). 2 ca lệch đều là *verifier PASS, người chấm FAIL*: `jug-23` run 3 và `jug-36` run 0 (A = 6 L, B = 5 L, target 1 L) trả lời `fill_a,pour_a_to_b,empty_b`: bình A đã có 1 L sau bước 2, bước `empty_b` là thừa.
- **Vá v2:** FAIL khi còn action sau lần đầu bình A đạt `target` (`steps_after_goal`). Chấm lại toàn bộ 200 lượt: **đúng 5 lượt** đổi từ PASS sang `steps_after_goal` (`jug-23` run 2 và 3, `jug-26` run 1, `jug-36` run 0, `jug-37` run 2), các lượt khác giữ nguyên code. Trên cùng 54 mẫu, v2 đồng ý 54/54; con số này **không độc lập** vì v2 được sửa từ chính 2 ca lệch này.
- **Phân loại 34 FAIL của v1 (tự động, kiểm lại bằng tay):** 14/34 do output **bị cắt ở `max_tokens = 1024`**: 12 `no_answer` (dừng giữa câu, không có dòng nào chứa "answer") + 2 `unknown_action` (dòng `ANSWER:` bị cắt giữa tên action: `…,pour_b_to`, `…,fill`). 20/34 còn lại là `wrong_final_state`. Không lượt nào (0/125) bị loại vì viết dòng đáp án sai định dạng (`**ANSWER:**`, `Answer:`).

## 4. Lệnh chạy lại

```powershell
# 1. Kiểm chứng environment + lời giải tham chiếu (50 seeds) và bộ test (183 tests)
python reference.py
python -m pytest -q

# 2. Sinh dataset (cần OPENAI_API_KEY / endpoint OpenAI-compatible)
python generate.py --base-url https://generativelanguage.googleapis.com/v1beta/openai `
  --api-key $env:OPENAI_API_KEY --model gemini-3.5-flash-lite `
  --seeds 0:50 --runs 4 --temp 0.7 --max-tokens 1024 --workers 4 --out data/raw.jsonl

# 3. Chấm lại bằng verifier v2, lọc trùng và đếm lại toàn bộ số liệu
python verifier.py data/raw.jsonl --out data/scored.jsonl
python filter.py --in data/scored.jsonl --accepted data/accepted.jsonl --rejected data/rejected.jsonl --errors data/api_errors.jsonl
python stats.py --in data/scored.jsonl

# 4. Lấy mẫu chấm tay (trên kết quả v1) và tính độ đồng ý
python review_sample.py sample --in data/scored_v1.jsonl --out data/manual_review.csv   # ghi đè cột human_pass đã chấm!
python review_sample.py score --csv data/manual_review.csv
```

`data/scored_v1.jsonl` là kết quả chấm bằng v1, giữ lại để đối chiếu. `verifier.py`
giữ nguyên các record `api_error` khi chấm lại; chúng không bị đổi thành lỗi định
dạng giả. Nếu máy có Ollama, có thể chạy hoàn toàn local với
`--base-url http://localhost:11434/v1 --model <model-local> --workers 1`. Máy tạo
dataset này không có Ollama/model local tại thời điểm rà soát, nên 75 lượt lỗi
quota được giữ nguyên và không được thay bằng lời giải tham chiếu.

## 5. Cấu hình & Số liệu Dataset

- **Model & Cấu hình (chạy ngày 2026-12-03):** `gemini-3.5-flash-lite` qua Google AI Studio OpenAI-compatible API (free tier), `seeds = 0:50` (50 seed), `runs = 4` lượt/seed, `temp = 0.7`, `max_tokens = 1024`, `verifier_version = v2` (số v1 trong ngoặc).

| Tầng | v2 (v1) | Ghi chú |
|---|---:|---|
| Tổng lượt sinh | 200 | 50 seed × 4 lượt (`data/raw.jsonl`) |
| Lượt lỗi API | 75 (75) | 37.5% tổng lượt; HTTP 429/503, tách riêng ở `data/api_errors.jsonl` |
| Lượt model trả lời và được chấm | 125 (125) | 200 − 75 |
| Lượt PASS | 86 (91) | **68.8% trên 125 lượt được chấm** (`pass_rate_evaluated = 0.688`); 43.0% nếu tính cả lỗi API vào mẫu số (`pass_rate = 0.43`) |
| Lượt FAIL verifier | 39 (34) | 20 `wrong_final_state`, 12 `no_answer`, 5 `steps_after_goal`, 2 `unknown_action` |
| Giữ lại sau bỏ trùng | 34 (37) | Bỏ PASS trùng theo `(capacity_a, capacity_b, target, actions)` (`data/accepted.jsonl`) |
| Bị loại | 91 dòng (88) | `data/rejected.jsonl` = 39 FAIL + 52 PASS trùng |

- **Theo task nội dung:** 50 seed chỉ cho **41 task khác nhau** theo `(capacity_a, capacity_b, target)`. 34 task có ít nhất một lượt được chấm: **17 có cả PASS lẫn FAIL**, 14 toàn PASS (v1: 15), 3 toàn FAIL (v1: 2; task `(9, 6, 3)` chỉ có 1 lượt được chấm và lượt đó bị v2 loại). 7 task chỉ có lỗi API.
- **Mẫu bị loại tiêu biểu** (`data/rejected.jsonl`, `stats.py`):
  1. `jug-23` (seed 23, run 3), `steps_after_goal`: `fill_a,pour_a_to_b,empty_b`, bình A đã có 1 L sau action 2, còn 1 action thừa.
  2. `jug-3` (seed 3, run 0), `wrong_final_state`: `jug A ends with 5 L, target is 2 L`.
  3. `jug-6` (seed 6, run 1), `no_answer`: output bị cắt ở 1024 tokens khi model còn đang tự kiểm lại lời giải, chưa viết dòng `ANSWER:`.
  4. `jug-1` (seed 1, run 1), `unknown_action`: `unknown action(s): 'pour_b_to'` (dòng `ANSWER:` bị cắt giữa tên action).
  5. `jug-4` (seed 4, run 1), `api_error`: `HTTP 429`, không tính là model bị verifier loại.

## 6. Giới hạn đã biết

- **Lỗi API làm thiếu dữ liệu:** 75/200 lượt (37.5%) lỗi HTTP 429/503 do rate limit của free tier khi chạy 4 luồng; **7/41 task không có lượt nào được chấm**. Chưa chạy lại; có thể chạy lại riêng các lượt này bằng `--workers 1 --sleep 2` hoặc model local. Không dùng `reference.py` để thay output model vì như vậy sẽ làm sai nguồn gốc dữ liệu.
- **Nhiều task quá dễ với model này:** 14/34 task được chấm toàn PASS, nên không phân biệt được lượt tốt và lượt xấu. Nhiều task chỉ cần 2 bước (ví dụ `fill_a,pour_a_to_b`). Muốn khó hơn thì nới dung tích bình hoặc bỏ task có lời giải tối ưu ngắn.
- **FAIL do hết token, không phải do giải sai:** 14/39 lượt FAIL là output bị cắt ở `max_tokens = 1024`. Số FAIL vì thế phản ánh cả giới hạn cấu hình, không chỉ năng lực model. Chưa chạy lại với `max_tokens` lớn hơn.
- **v2 chặt hơn prompt:** prompt chỉ yêu cầu "measure exactly … in jug A", không nói phải dừng ngay khi đạt mục tiêu. 5 lượt bị v2 loại vẫn làm đúng điều prompt hỏi; nhóm loại chúng vì bước thừa làm giảm chất lượng mẫu. Lần sinh sau nên ghi rõ quy tắc này trong prompt.
- **Chấm tay còn hạn chế:** 54 mẫu, một người chấm, lấy mẫu trên kết quả v1; độ đồng ý 54/54 của v2 không độc lập (xem mục 3). Chưa có mẫu chấm tay mới cho v2.
- Verifier chỉ kiểm tra chuỗi `actions` ở dòng `ANSWER:` và trạng thái bình A, không kiểm tra lập luận trong phần giải thích trước `ANSWER:`. Bước thừa *trước* khi đạt mục tiêu (`noop_steps`, ví dụ `empty_a` khi bình A đang rỗng) vẫn PASS miễn không vượt quá `MAX_ACTIONS = 40`.

---
*Ghi chú: Có sử dụng AI coding assistant trong quá trình viết `verifier.py`, `test_verifier.py`, `review_sample.py`, script pipeline (`generate.py`, `filter.py`, `stats.py`, `test_pipeline.py`) và soạn `README.md`.*
