# "AI để phân tích báo cáo": các cách hiểu và phương án để chọn

> Câu giao việc: *"ngoài cái BI thì tìm hiểu thêm AI để phân tích báo cáo nữa nhé"*.
> Vướng mắc: team **làm ra** báo cáo, không phải người **dùng** báo cáo để quản trị.
> Mục tiêu của file: có căn cứ để **xác nhận đích (target) với sếp** trước khi xin quyền.

---

## 0. Bối cảnh quy mô: phòng làm ~100 loại báo cáo

4 báo cáo mẫu (BC01/01A/02/02A) chỉ là **1 phần nhỏ**. Điều này đổi cách chấm phương án:

- **Phương án nào phải viết cấu hình tay cho từng báo cáo sẽ không mở rộng được.** 100 báo cáo × vài giờ cấu hình = vài trăm giờ.
- Ưu tiên phương án **không cần cấu hình**, hoặc **tự sinh cấu hình từ SQL gốc** (team đã có SQL của từng báo cáo).
- Thứ tự hợp lý:
  1. **Kiểm kê 100 báo cáo**: loại (BI/Simple), tần suất, người nhận, cấp dữ liệu (tổng hợp hay cấp KH/thẻ), có SQL gốc không.
  2. Chọn **nhóm báo cáo** giống nhau để thí điểm, thay vì chọn 1 báo cáo lẻ.
- Soát lỗi (PA-C) chia 2 tầng:
  - **Tầng chung, không cấu hình**, áp cho cả 100 báo cáo: số dòng, trùng, rỗng, âm, lệch tổng, biến động so với kỳ trước.
  - **Tầng riêng** (công thức, ngưỡng nghiệp vụ): chỉ cho báo cáo quan trọng, cấu hình sinh từ SQL.
- Đọc BRD → cột (PA-B) **không bị ảnh hưởng** bởi số báo cáo. Nó phục vụ mọi BRD mới, nên càng nhiều báo cáo càng có giá trị.

## 1. Năm cách hiểu câu của sếp

| # | Sếp có thể muốn | Dấu hiệu nghe ra | Ai hưởng lợi |
|---|---|---|---|
| H1 | **Báo cáo team phát ra có kèm nhận xét/tóm tắt tự động** ("báo cáo biết nói") | Sếp/khách hàng nội bộ than "báo cáo nhiều số, không biết đọc gì" | Người nhận báo cáo |
| H2 | **AI giúp team làm báo cáo nhanh hơn** (BRD → cột DB → SQL, kiểm tra số) | Sếp than "làm báo cáo lâu, phụ thuộc dev" | Chính team |
| H3 | **AI kiểm soát chất lượng báo cáo trước khi phát hành** | Từng có sự cố số sai, lệch tổng, phải đính chính | Team + uy tín team |
| H4 | **Người dùng tự hỏi dữ liệu, giảm yêu cầu ad-hoc** (hỏi đáp/self-service) | Team bị dội yêu cầu "kéo giúp số này" | Cả hai |
| H5 | **Theo xu hướng: "BI có Copilot rồi, mình có gì về AI?"** | Sếp vừa xem demo Power BI Copilot / nghe hội thảo | Hình ảnh team |

Câu "**ngoài** cái BI" gợi ý: BI (Power BI) đã là một mảng, còn AI là mảng **bổ sung**, chưa có hình hài. Vì vậy **H5 + H1** có khả năng cao nhất. Nhưng với một team làm báo cáo, **H2/H3 mới là chỗ tạo ra giá trị đo được**. Không nên đoán. Hãy đưa sếp một "menu" để chọn (mục 5).

---

## 2. Các phương án

### PA-A. Báo cáo kèm nhận xét tự động (Narrative)
- **Làm gì:** mỗi kỳ chạy báo cáo, Python tính FACT, AI viết 5–8 dòng nhận xét, máy kiểm chứng số trước khi gửi.
- **Đầu ra:** trang "Điểm chính / Xu hướng / Rủi ro" đính kèm báo cáo hiện có.
- **Đã có demo:** ✅ `analyst brief`, `analyst ask`, web UI, kiểm chứng tô đỏ (bộ bẫy 63/63).
- **Quyền cần:** dữ liệu tổng hợp của báo cáo (không cần dữ liệu khách hàng chi tiết). Dùng Copilot Chat với **số đã tổng hợp**, cần duyệt việc này.
- **Rủi ro:** AI viết hay nhưng sai → đã có lớp kiểm chứng. Người nhận có thể không đọc.

### PA-B. Trợ lý dựng báo cáo từ BRD (BRD → cột DB → SQL nháp)
- **Làm gì:** đọc ảnh form BRD, đoán cột Oracle tương ứng, sinh SQL kiểm và SQL nháp.
- **Đã có demo:** ✅ `colfinder` (top-1 83–92%, top-3 94–97% trên dữ liệu giả), OCR form, web UI.
- **Quyền cần:** đọc **từ điển dữ liệu** Oracle (`ALL_TAB_COLUMNS`, comment), không cần đọc dữ liệu thật. Tùy chọn: lấy mẫu giá trị, `V$SQL`.
- **Giá trị đo được:** số giờ dò cột cho 1 BRD (trước/sau), số lần phải hỏi dev.
- **Rủi ro:** đoán sai cột → có SQL kiểm để xác nhận, người vẫn quyết.

### PA-C. Kiểm soát chất lượng báo cáo trước phát hành (QA tự động)
- **Làm gì:** trước khi gửi, máy soát trùng khóa, thiếu dữ liệu, lệch công thức, lệch tổng so với nguồn, biến động bất thường, ĐVCNT/KH vượt ngưỡng tái diễn.
- **Đã có demo:** ✅ phần lớn nằm trong `analyst` (FACT nhóm CHẤT LƯỢNG, `--doi-chieu`). Đã bắt được lỗi cài sẵn M0007 lệch công thức, trùng khóa.
- **Quyền cần:** như PA-A. **Gần như không cần AI**, nên dễ được duyệt nhất.
- **Giá trị đo được:** số lỗi bắt trước phát hành, số lần phải đính chính.

### PA-D. Hỏi đáp tự phục vụ (Text-to-SQL / hỏi trên dữ liệu)
- **Làm gì:** người dùng gõ câu hỏi, hệ thống sinh SQL và trả số.
- **Đã có demo:** ⚠️ một phần (`ask` trên dữ liệu 1 báo cáo). Chưa có text-to-SQL trên datalake.
- **Quyền cần:** **nhiều nhất**: truy cập dữ liệu, LLM được duyệt, phân quyền theo người hỏi.
- **Rủi ro:** cao nhất (SQL sai mà trông đúng, lộ dữ liệu). Không hợp làm bước đầu.

### PA-E. Dùng AI có sẵn trong Power BI (Copilot for Power BI)
- **Làm gì:** bật Copilot trong Power BI để tóm tắt trang và hỏi đáp trên mô hình.
- **Điều kiện:** cần **capacity trả phí Fabric F2+ hoặc Power BI Premium P1+**. Pro/PPU đơn lẻ không đủ, bản dùng thử không hỗ trợ. Có thể phải xin admin bật tenant setting.
- **Hạn chế:** không áp dụng cho báo cáo **Simple** (chỉ có trên màn hình). Brief yêu cầu phải dùng được cho cả 2 loại.
- **Đã có demo:** ❌ (cần quyền/chi phí). Nhưng **phải nêu** để sếp thấy đã cân nhắc, vì "ngoài cái BI" có thể chính là đây.

### PA-F. Team chuyển từ "làm báo cáo" sang "cung cấp insight"
- **Làm gì:** dùng A + C để team gửi kèm **cảnh báo nghiệp vụ** (chi nhánh nóng, KH vượt hạn mức tái diễn, thẻ giao dịch tập trung) cho bộ phận giám sát.
- **Đã có demo:** ✅ `analyst lienbc` (gộp BC01 + BC01A theo chi nhánh, so kỳ trước).
- **Rủi ro:** đụng chức năng của bộ phận khác (giám sát/rủi ro). Cần sếp đồng ý về phạm vi.

---

## 3. Chấm điểm (1 = kém, 5 = tốt)

| Tiêu chí | Trọng số | A Narrative | B BRD→SQL | C QA | D Hỏi đáp | E PBI Copilot | F Insight |
|---|---|---|---|---|---|---|---|
| Hợp vai trò team "làm báo cáo" | 3 | 4 | **5** | **5** | 3 | 3 | 3 |
| Giá trị đo được nhanh | 3 | 3 | **5** | 4 | 3 | 2 | 3 |
| Ít quyền / dễ duyệt | 3 | 4 | 4 | **5** | 1 | 2 | 3 |
| Chi phí cố định, không phát sinh | 2 | 4 | **5** | **5** | 2 | 1 | 4 |
| Dùng được cho cả BI lẫn Simple | 2 | **5** | **5** | **5** | 3 | 1 | **5** |
| Demo được ngay bằng dữ liệu giả | 2 | **5** | **5** | **5** | 2 | 1 | 4 |
| Đúng "AI để phân tích báo cáo" theo nghĩa đen | 2 | **5** | 2 | 2 | 4 | **5** | 4 |
| **Tổng có trọng số (tối đa 85)** | | **71** | **76** | **76** | 43 | 37 | 61 |

Thứ hạng hiện tại: **B = C (76) > A (71) > F (61) > D (43) > E (37)**. Đây là chấm theo thông tin hiện có. **Đổi trọng số dòng cuối thành 5** (nếu sếp chắc chắn muốn "AI phân tích") thì A lên hạng 1 (A 86, B 82, C 82).

---

## 4. Khuyến nghị

**Trình bày như một gói 3 tầng, để sếp chọn ưu tiên. Đừng trình bày 1 đáp án:**

1. **Tầng 1 – QA + Narrative cho báo cáo đang làm (C + A).** Trả lời đúng câu "AI phân tích báo cáo", lại hợp vai trò team, gần như không cần quyền mới.
2. **Tầng 2 – Trợ lý BRD → SQL (B).** Giải bài toán đau nhất của team (dev không hợp tác, datalake lộn xộn). Chỉ cần quyền đọc từ điển dữ liệu.
3. **Tầng 3 – Để sau, khi có ngân sách/quyền:** D (hỏi đáp) và E (Power BI Copilot). Nêu rõ điều kiện và vì sao chưa làm.

Lý do: **an toàn khi chưa biết sếp muốn gì**. Dù sếp hiểu theo H1, H2, H3 hay H5 thì đều có câu trả lời và demo sẵn.

---

## 5. Câu hỏi xác nhận target với sếp (gửi trước, hoặc hỏi ngay đầu buổi)

Đây là câu hỏi đóng, chọn được, không bắt sếp phải nghĩ lại từ đầu:

> "Em hiểu 'AI phân tích báo cáo' có thể theo 3 hướng, anh/chị ưu tiên hướng nào trước ạ?
> 1. Báo cáo team gửi đi có **kèm nhận xét/cảnh báo tự động** (người nhận đọc nhanh hơn).
> 2. AI giúp **team làm báo cáo nhanh và ít sai hơn** (đọc BRD ra cột/SQL, tự soát lỗi trước khi gửi).
> 3. Người dùng **tự hỏi số liệu** (cần thêm quyền và chi phí, như Power BI Copilot).
>
> Em đã có demo hướng 1 và 2 trên dữ liệu giả lập, khoảng 10 phút."

Câu hỏi phụ, nếu có thời gian:
- Người đọc kết quả là ai: sếp, khối nghiệp vụ, hay team?
- Có sự cố số sai/đính chính nào gần đây không? (Nếu có → C là điểm vào mạnh nhất.)
- Công ty có kế hoạch Fabric/Premium không? (Quyết định E còn khả thi hay không.)
- Dữ liệu tổng hợp (không có thông tin khách hàng) có được đưa vào Copilot Chat không?

---

## 6. Kịch bản demo 10 phút (toàn bộ bằng dữ liệu giả lập)

| Phút | Nội dung | Lệnh / màn hình |
|---|---|---|
| 0–1 | Vấn đề: báo cáo nhiều số, ít lời; làm báo cáo mới phụ thuộc dev | – |
| 1–4 | **A + C:** chọn BC01A, bấm tạo FACTS → brief tự động; chỉ ra cảnh báo M0007 lệch công thức (máy tự bắt) | Web UI tab "Phân tích báo cáo" |
| 4–5 | **Điểm khác biệt:** dán câu trả lời AI có 1 số bịa → máy tô đỏ, gợi ý số đúng | Ô "Kiểm chứng" |
| 5–6 | **F:** nút "Chi nhánh nóng": gộp 2 báo cáo, so kỳ trước | Web UI |
| 6–9 | **B:** thả ảnh form BRD → ra cột Oracle + SQL nháp + cảnh báo bảng master/bảng form | Web UI tab "Tìm cột cho BRD" |
| 9–10 | Xin quyết định: chọn tầng ưu tiên + quyền tối thiểu (đọc từ điển dữ liệu; duyệt đưa số tổng hợp vào Copilot) | – |

**Nói thật trong demo:** số đo là trên dữ liệu giả; tên cột/ngưỡng trong cấu hình là giả định; chưa chạy trên Windows/Oracle thật.

---

## 7. Câu hỏi sếp có thể hỏi và cách trả lời

| Sếp hỏi | Trả lời ngắn |
|---|---|
| "Sao không dùng luôn Copilot trong Power BI?" | Cần capacity F2+/P1+ (chi phí), và không áp dụng cho báo cáo Simple. Cách của em dùng được cả hai và chỉ cần Copilot Chat đang có. |
| "AI bịa số thì sao?" | Số do Python tính. AI chỉ diễn giải. Máy kiểm từng con số, kỳ, đối tượng, hạng; dòng sai bị tô đỏ. |
| "Có lộ dữ liệu không?" | Chỉ đưa số **đã tổng hợp**; phần tìm cột chỉ đọc tên/chú thích cột, không đọc dữ liệu khách hàng. |
| "Tốn bao nhiêu?" | Chạy trên máy cá nhân, thư viện miễn phí, Copilot Chat đã có → chi phí cố định ≈ 0. |
| "Bao lâu dùng được?" | Thí điểm 1 báo cáo + 1 BRD thật trong 2–4 tuần, sau khi có quyền đọc từ điển dữ liệu. Chỉ dùng thật khi bộ test 100%. |
| "Team mình làm báo cáo, cần gì phân tích?" | Đúng, nên trọng tâm là **làm báo cáo nhanh hơn, ít sai hơn, dễ đọc hơn** (B, C, A), không phải thay người dùng ra quyết định. |

---

## Tài liệu bổ sung
- [Ước lượng giá trị (điền số)](docs_phuong_an/01_uoc_luong_gia_tri.md)
- [Bản 1 trang gửi sếp](docs_phuong_an/02_one_pager.md)
- [Lộ trình 30-60-90 và quyền theo mốc](docs_phuong_an/03_lo_trinh.md)
- [Đối chiếu công cụ ngoài](docs_phuong_an/04_doi_chieu_cong_cu.md)
- [Rủi ro tuân thủ](docs_phuong_an/05_tuan_thu.md)
- [Trình bày khi chưa nắm nghiệp vụ](docs_phuong_an/07_trinh_bay_khi_chua_nam_nghiep_vu.md)

## 8. Nguồn tham khảo
- Yêu cầu Copilot trong Power BI (capacity F2+/P1+, không hỗ trợ trial): [Microsoft Learn – Enable Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-enable-power-bi), [Fabric Copilot capacity](https://learn.microsoft.com/fabric/enterprise/fabric-copilot-capacity)
- Narrative tự động gắn với ngữ cảnh báo cáo (exception, so sánh): [Oracle – From numbers to narratives](https://blogs.oracle.com/futurestate/post/from-numbers-to-narratives-oracles-gen-ai-turns-your-data-into-action)
- Rủi ro chính của GenAI BI là chất lượng dữ liệu và thiếu kiểm chứng: [LatentView – GenAI for BI](https://www.latentview.com/blog/generative-for-business-intelligence/), [Databox – AI-generated reports](https://databox.com/how-to-create-ai-generated-business-reports)
- Mức áp dụng generative BI còn thấp (đa số mới đang tìm hiểu): [IBM – Generative BI](https://ibm.com/think/topics/generative-business-intelligence)
