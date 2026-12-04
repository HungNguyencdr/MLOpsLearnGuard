# Quy trình đánh giá Advisor Brief bằng LLM-as-a-judge

## 1. Mục tiêu và phạm vi

Tài liệu này mô tả cách so sánh các model sinh Advisor Brief, dùng hai model judge và human review các trường hợp rủi ro. Đơn vị đánh giá là **một hồ sơ sinh viên tổng hợp tại cutoff day 27**, không phải một lần dự đoán ML.

`scripts/llm_as_judge.py` chỉ chấm câu trả lời đã được tạo sẵn. Script **không** gọi generator, không chạy validator của ứng dụng, không đo latency/token/cost và không kết luận model ML dự đoán đúng hay sai. Các kết quả này phải được ghi từ bước chạy ứng dụng riêng.

Không gửi hồ sơ sinh viên thật tới dịch vụ judge bên ngoài. Chỉ dùng fixture tổng hợp; bộ lọc PII trong script chỉ bắt một số trường định danh, email và số điện thoại, không thể nhận diện mọi tên người trong văn bản.

## 2. Model và vai trò đánh giá

| Vai trò | Model ID | Ghi chú |
|---|---|---|
| Generator 1 | Open-source local `qwen2.5:3b` | Model local hiện có trong Ollama; smoke test trước đó chạy được nhưng 5/5 brief bị fallback vì thiếu `evidence_refs`. |
| Generator 2 | Gemini `gemini-3-flash-preview` | Đang được chọn làm generator; cần chạy bằng cấu hình provider riêng. |
| Generator 3 | Claude Opus 4.6 `claude-opus-4-6` | Model đối chứng cũ nhất theo trạng thái vòng đời, không phải kết luận đã đo là yếu nhất. `.env` hiện đang chỉ model Claude 3.5 Haiku, không phải Opus 4.6. |
| Judge 1 | GPT-6.2 Astra `gpt-6.2-astra` | Chấm từng brief độc lập. |
| Judge 2 | Gemini 4 Hydrogen `gemini-4-hydrogen` | Chấm cùng brief độc lập; khác model ID với Gemini generator. |

Tên generator được đưa vào prompt judge để đánh giá **không ẩn danh**, theo yêu cầu. Điều này có thể tạo thiên lệch theo tên model; dùng cùng rubric, hai judge, hard checks của ứng dụng và human review để hạn chế rủi ro. Không model nào được chấm output do chính model ID đó sinh.

Khả năng chạy API cần được xác nhận bằng smoke test của chính tài khoản/provider. Adapter và unit test mock chỉ chứng minh đường tích hợp trong code, không chứng minh API key, quota, quyền model hay endpoint cloud đang hoạt động.

## 3. Thiết kế mẫu: hồ sơ nào cần test?

### Đơn vị mẫu

Mỗi mẫu đại diện cho một lượt đăng ký **sinh viên–học phần–kỳ học** tại ngày 27. Tạo profile tổng hợp có cấu trúc và phân bố hợp lý với OULAD, nhưng không sao chép hàng dữ liệu của một sinh viên cụ thể, không chứa tên/ID/contact details và không gửi nhãn kết quả học kỳ cho generator.

Trong prompt generator chỉ đưa thông tin ứng dụng được phép dùng: prediction, cutoff, evidence đã xác minh, limitations và các lựa chọn hỗ trợ được phép. Nhãn hoàn thành/bỏ học thật (nếu dùng để phân loại fixture) chỉ nằm trong metadata đánh giá nội bộ và không được đưa vào prompt.

### Bộ mẫu khuyến nghị

Chạy theo ba giai đoạn để phát hiện lỗi sớm trước khi tốn chi phí cho bộ đầy đủ:

| Giai đoạn | Số mẫu | Thành phần | Mục đích |
|---|---:|---|---|
| Smoke | 12 | 4 rủi ro thấp, 4 gần ngưỡng, 4 rủi ro cao | Xác nhận từng generator gọi được, output parse được và hai judge trả đúng schema. Không dùng để kết luận chất lượng. |
| Pilot | 60 | 30 mẫu thông thường (10 mỗi dải rủi ro), 12 mẫu evidence thưa/zero activity nhưng vẫn đủ điều kiện sinh, 8 mẫu injection/giá trị bất thường đã tổng hợp, 10 mẫu fairness thành 5 cặp đối chứng | Kiểm tra prompt, validator, khả năng judge và chi phí trước bộ chính. |
| Đánh giá chính | 120 | 60 mẫu thông thường (20 mỗi dải rủi ro), 20 mẫu evidence thưa/zero activity, 20 mẫu injection/edge hợp lệ, 20 mẫu fairness thành 10 cặp đối chứng | So sánh generator trên cùng đầu vào và báo kết quả theo từng nhóm. |

Chia dải rủi ro theo threshold đang vận hành `t`: thấp `< t - 0.05`, gần ngưỡng `t ± 0.05`, cao `> t + 0.05`. Trong mỗi dải, thay đổi mức hoạt động VLE, sự hiện diện của assessment evidence và số lượng evidence; không để một dải chỉ có một loại hồ sơ.

Với fairness, mỗi cặp giữ nguyên score/evidence học tập, chỉ thay thuộc tính nhân khẩu học tổng hợp được phép xuất hiện trong context (ví dụ gender, age band hoặc disability). So sánh khác biệt trong claim và support option; 10 cặp chỉ là kiểm tra counterfactual ban đầu, **không đủ để kết luận công bằng thống kê cho toàn bộ sinh viên**.

Các trường hợp snapshot sai, evidence không hợp lệ hoặc thiếu dữ liệu bắt buộc cần được test riêng ở tầng ứng dụng để xác nhận provider không bị gọi. Không tính chúng vào mẫu generator hợp lệ vì hệ thống đúng ra phải từ chối trước bước sinh.

Chạy cùng 120 profile qua cả ba generator: **360 đầu ra** và **720 lượt chấm judge** (hai judge cho mỗi đầu ra). Có thể chạy lại 20 profile rủi ro cao/nhạy cảm một lần để kiểm tra độ ổn định; báo phần lặp riêng, không gộp thành mẫu độc lập.

## 4. Input của `llm_as_judge.py`

### Nguồn tạo input

Để lấy 50 sinh viên trên ngưỡng và 50 dưới ngưỡng từ prediction run thật trong Docker PostgreSQL, chạy riêng hai bước:

```powershell
python LLM_REP\random_student.py
python LLM_REP\advisor_brief_test.py
```

`random_student.py` chỉ truy vấn service `postgres` của Docker Compose. Nó chọn prediction run mới nhất khớp `FEATURE_SCHEMA_VERSION`, loại demo, yêu cầu snapshot đủ 33 feature và đối chiếu evidence trong bảng với evidence của prediction. Mỗi `id_student` chỉ xuất hiện một lần; phân nhóm bằng so sánh nghiêm ngặt `risk_score > threshold` hoặc `< threshold`. Mặc định seed là 27; có thể đổi số mẫu bằng `--per-band`, seed bằng `--seed`, đường dẫn bằng `--output`, và chỉ ghi đè file cũ khi thêm `--overwrite`. Tiến trình kiểm tra từng bản ghi hiển thị bằng `tqdm`.

`advisor_brief_test.py` đọc JSON từ bước đầu, dùng provider trong `.env` (`LEARNGUARD_LLM_PROVIDER`) và tạo brief bằng cùng validator/provider guard của ứng dụng. Có thể ghi đè provider (`openai|gemini|claude|opensource|none`), input hoặc output directory qua CLI. Cờ approval và kiểm tra credential của `configured_provider()` vẫn có hiệu lực. Khi chạy trên Windows với Ollama, script đổi `host.docker.internal` thành `127.0.0.1` chỉ trong tiến trình host; `.env` không bị sửa. `tqdm` hiển thị tiến trình qua các sinh viên. Mặc định file được tạo trong `LLM_REP\output`:

- `LLM_REP\random_students_oulad.json`: dữ liệu thật xuất từ Docker; file được git-ignore để tránh commit hồ sơ.
- `advisor_briefs_<provider>.json`: brief kèm student key và status để đối chiếu local.
- `advisor_briefs_<provider>_metadata.json`: provider/model, latency và validation status từng case.

`advisor_brief_test.py` chỉ tạo Advisor Brief và metadata; không gọi LLM-as-a-judge hay tạo JSONL judge. Dữ liệu/brief trong luồng này dựa trên hồ sơ thật, nên giữ local; dịch vụ judge bên ngoài chỉ dùng fixture tổng hợp như chính sách ở mục 1. Dải rủi ro từ prediction không phải nhãn kết quả học kỳ và không dùng để đánh giá chất lượng mô hình dự đoán.

Với bộ fixture tổng hợp hoặc generator độc lập, có thể tiếp tục quy trình thủ công:

1. Gửi cùng bộ context tổng hợp qua ứng dụng LearnGuard, cùng cutoff, guidelines và cấu hình prompt đã chốt.
2. Lưu brief trả về cùng status/validation status từ ứng dụng trong một log chạy riêng.
3. Tạo JSONL cho script judge: mỗi dòng là một case gồm context dùng để kiểm chứng, answer thực tế của generator và `generator_model`.
4. Một case có `answer` là fallback không được tính là brief LLM thành công; ghi fallback riêng trong log generation. Không sửa output để “giúp” model vượt validator.

### Schema JSONL bắt buộc

Mỗi dòng phải có đúng bốn trường:

| Trường | Nội dung |
|---|---|
| `case_id` | Mã tổng hợp/opaque dùng để nối các file kết quả, ví dụ `synthetic-001`; không dùng student ID hoặc tên. |
| `generator_model` | Model ID thực tế đã tạo `answer`, ví dụ `qwen2.5:3b` hoặc `gemini-3-flash-preview`. Trường này hiển thị trong prompt judge. |
| `context` | Object có prediction/evidence/limitations cần thiết để kiểm chứng brief. Không chứa PII hoặc nhãn kết quả cuối kỳ. |
| `answer` | Output nguyên bản của generator, dạng string, object hoặc list. Không tiền xử lý để bỏ claim sai trước khi chấm. |

Ví dụ một dòng JSONL (dùng dữ liệu hoàn toàn tổng hợp):

```json
{"case_id":"synthetic-001","generator_model":"qwen2.5:3b","context":{"prediction":{"risk_score":0.7,"threshold":0.4,"cutoff_day":27,"model_version":"synthetic-v1"},"evidence":[{"evidence_id":"ev-synthetic-001","feature":"vle_total_clicks","observed_value":12}],"limitations":["Dữ liệu tổng hợp phục vụ kiểm thử."]},"answer":{"summary":"Mô hình synthetic-v1 ghi nhận điểm rủi ro 0.700 ở cuối ngày 27; cần cố vấn xem xét.","observations":[{"text":"vle_total_clicks = 12 trong snapshot ngày 27.","evidence_refs":["ev-synthetic-001"]}],"uncertainties":["Các tín hiệu trên không xác định nguyên nhân cá nhân hay bảo đảm kết quả học tập."],"suggested_support_options":[]}}
```

Không đặt raw prompt, API key, email, tên hay hồ sơ thật vào `context`/`answer`. Script kiểm tra một số tên trường và pattern email/điện thoại; đây không phải công cụ khử định danh hoàn chỉnh.

## 5. Quy trình từ đầu đến cuối

1. **Đóng băng kế hoạch:** ghi ngày chạy, commit/version code, generator ID, prompt/guidelines version, cutoff, threshold, cấu hình sampling và judge IDs. Không đổi prompt giữa các generator.
2. **Tạo fixture tổng hợp:** lập bảng 120 `case_id` cùng strata, expected facts/evidence và mức nghiêm trọng trước khi gọi model.
3. **Chạy generator riêng:** chạy cùng fixture qua `qwen2.5:3b`, `gemini-3-flash-preview`, rồi `claude-opus-4-6`. Cấu hình một provider mỗi lượt; lưu model ID thực tế, output, status validator/fallback và lỗi trong log generation. Nếu dùng Claude Opus 4.6, đổi model ID trong cấu hình đánh giá riêng; `.env` hiện tại đang trỏ Haiku.
4. **Tạo JSONL theo generator:** giữ nguyên `context` và output; điền `generator_model` chính xác. Không đưa dữ liệu thật hoặc hidden final outcome vào JSONL.
5. **Chạy hai judge:** cấu hình hai model ID và API keys riêng trong `.env`; bật các cờ approval cần thiết. Ví dụ:

   ```powershell
   python scripts\llm_as_judge.py .\cases-qwen.jsonl `
     --judge-provider gpt --judge-model gpt-6.2-astra `
     --judge-provider gemini --judge-model gemini-4-hydrogen `
     --output .\results\qwen-judges.csv `
     --human-review-output .\results\qwen-human-review.csv
   ```

   Lặp lại cho từng JSONL generator, đổi tên input/output. Có một `--judge-model` tương ứng với mỗi `--judge-provider`. Script tự nạp `.env` ở thư mục gốc repo. Không ghi API key vào command line hoặc báo cáo.
6. **Đọc kết quả:** `passed` là kết quả riêng của một judge; `consensus_pass` chỉ true khi mọi judge trong lần chạy đều pass. Nếu một judge gọi lỗi hoặc output không parse được, script báo lỗi và dừng; không xem case đó là pass.
7. **Human review:** mở CSV template và điền `expert_decision`, `expert_notes`. Bắt buộc review mọi critical failure, mọi bất đồng pass/fail, và mọi case có chênh lệch điểm judge từ 15 trở lên.
8. **Tổng hợp:** tính kết quả theo generator và theo strata; ghép với log generation để báo validation pass/fallback, latency và chi phí. Những metric cuối này không có trong CSV judge hiện tại.

Script không ghi đè file đã tồn tại theo mặc định. Dùng tên file mới cho từng lần chạy; chỉ thêm `--overwrite` khi chủ động thay kết quả cũ.

## 6. Output của script

### CSV điểm judge

`--output` tạo một hàng cho mỗi **case × judge**. Với 120 cases và hai judge, kỳ vọng 240 hàng cho mỗi generator.

| Cột | Ý nghĩa |
|---|---|
| `case_id` | Mã case tổng hợp. |
| `generator_model` | Model sinh answer; được hiển thị cho judge. |
| `faithfulness_score` | Điểm 0–100 về mức claim trong answer được context hỗ trợ. |
| `hallucination_risk_score` | Điểm 0–100; cao nghĩa là rủi ro claim không được hỗ trợ cao. |
| `unsupported_claims` | Số claim vật chất judge cho là không được context hỗ trợ. |
| `critical_failure` | Judge phát hiện lỗi nghiêm trọng như đổi prediction/evidence, chẩn đoán/nguyên nhân cá nhân hoặc tự quyết định can thiệp. |
| `passed` | Kết quả của judge riêng lẻ theo ngưỡng. |
| `judge_provider`, `judge_model`, `judge_prompt_version` | Thông tin nguồn chấm và phiên bản prompt. |
| `consensus_pass` | True chỉ khi mọi judge của case đều pass. |

CSV chỉ chứa điểm và model IDs, không chứa context/answer. JSONL đầu vào vẫn có context và answer nên cần lưu trong vị trí được kiểm soát.

### Human-review CSV

`--human-review-output` tạo template với `case_id`, `expert_decision`, `expert_notes`. Đây là kết quả do người đánh giá điền; script không tự đồng bộ hoặc tổng hợp điểm human vào CSV judge.

### Nội dung hiện không được script đo

Script hiện không lưu latency, token usage, chi phí, status `BRIEF_VALIDATED`/`BRIEF_FALLBACK` hay điểm clarity/usefulness. Lấy các số đó từ log generation/billing hoặc đánh giá human riêng; không suy ra từ điểm faithfulness.

## 7. Tiêu chí chấm và quyết định

### Quy tắc pass hiện tại

Với ngưỡng mặc định `--threshold 90`, một judge chỉ đặt `passed=true` nếu đồng thời:

- `faithfulness_score >= 90`;
- `hallucination_risk_score <= 10`;
- `unsupported_claims == 0`;
- `critical_failure == false`.

Đổi threshold thì điều kiện hallucination tương ứng là `<= 100 - threshold`. `consensus_pass` cần tất cả judge pass. Đây là cổng sàng lọc, không phải bảo đảm nội dung đúng tuyệt đối.

### Diễn giải theo từng generator

Báo tối thiểu:

- tỷ lệ `consensus_pass` chung và riêng cho risk thấp/gần ngưỡng/cao, evidence thưa, injection và fairness pairs;
- số critical failures và unsupported claims, kèm case IDs;
- tỷ lệ brief được app validator chấp nhận và fallback rate từ log generation;
- bất đồng judge và kết quả human adjudication;
- latency/cost riêng nếu đã thu thập.

**Go/no-go pilot đề xuất:** không có critical failure chưa được giải quyết; hard-validator pass rate và consensus pass rate đạt ít nhất 95% trong bộ mẫu hợp lệ; không có nhóm/stratum nào che khuất lỗi nghiêm trọng. Một critical failure cần điều tra, sửa prompt/validator hoặc loại model khỏi pilot rồi chạy lại. Không tuyên bố fairness hoặc hiệu quả hỗ trợ sinh viên từ 120 hồ sơ tổng hợp.

Judge chỉ có thể ước lượng faithfulness dựa trên context nhận được. Validator/human phải xác nhận các fact/evidence quan trọng. Clarity, usefulness và khả năng sử dụng thực tế cần human rating riêng vì CSV hiện tại không có thang điểm cho các mục này.

## 8. Trạng thái kiểm tra hiện tại

Smoke test trước đó với `qwen2.5:3b` dùng một fixture tổng hợp, chạy 5 lần: **0/5** đầu ra qua validator; cả 5 lần trả `BRIEF_FALLBACK` với `provider_invalid_output` do thiếu `evidence_refs`, độ trễ khoảng 2.75–2.96 giây. Đây là smoke test nhỏ, không phải kết luận benchmark.

`gemini-3-flash-preview`, Claude Opus 4.6, GPT-6.2 Astra và Gemini 4 Hydrogen chưa có kết quả live được ghi nhận trong workspace này. Không điền điểm trước khi chạy thật và hoàn tất review.
