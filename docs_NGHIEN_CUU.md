# Nghiên cứu: repo/công cụ liên quan (12/2026)

| Nhóm | Repo / công cụ | Dùng được gì cho team |
|---|---|---|
| Schema matching | [Magneto – VIDA-NYU/magneto-matcher](https://github.com/VIDA-NYU/magneto-matcher) ([paper](https://arxiv.org/abs/2412.08194)) | Mô hình 2 tầng: model nhỏ lọc ứng viên, LLM xếp hạng lại. colfinder đang làm tầng 1 bằng luật; tầng 2 thêm LLM local sau |
| Schema matching | Valentine (delftdata/valentine) | Bộ thuật toán so khớp cột theo tên + giá trị (COMA, Jaccard, Distribution) – tham khảo cho tín hiệu giá trị |
| Schema linking DB lớn | [AutoLink](https://github.com/wzy416/AutoLink) ([paper](https://arxiv.org/pdf/2511.17190v1)) | Agent mở rộng dần tập bảng liên quan thay vì nhồi cả schema; hợp với "datalake" hàng nghìn cột |
| Schema linking | [Bidirectional retrieval](https://arxiv.org/html/2510.14296v2) | Tìm theo bảng trước + theo cột trước rồi gộp → giống bước "cùng bảng" của colfinder |
| Oracle | [Schema Discovery Agent](https://blogs.oracle.com/cloud-infrastructure/schema-discovery-agent-for-nl2sql-ai), [OCI SQL agent](https://docs.oracle.com/en/solutions/oci-gen-ai-sql/index.html) | Ý tưởng: sinh mô tả nghiệp vụ cho từng bảng/cột → lớp ngữ nghĩa. Oracle ghi nhận agent "mất tập trung" khi có ~500 bảng |
| Text-to-SQL local | [Vanna](https://dev.to/aairom/how-to-use-vannaai-to-query-your-database-with-open-source-language-models-5ado), [WrenAI](https://github.com/ph3ll3r/WrenAI) (bản gốc Canner/WrenAI), [LocalSQLAgent](https://github.com/tokligence/LocalSQLAgent) | Vanna: RAG trên DDL + tài liệu + cặp câu hỏi/SQL đã đúng → nạp kho SQL cũ của team. Chạy với Ollama |
| Data catalog | DataHub, OpenMetadata, Amundsen | Nặng, cần server; chỉ đáng khi công ty muốn catalog chung |

## Kết luận
- Không có repo nào giải đúng bài "BRD tiếng Việt → cột Oracle không tài liệu". Các repo trên giải text-to-SQL **khi schema đã có mô tả**.
- Nút thắt của team là thiếu mô tả → **colfinder** tự tạo mô tả từ: từ điển nghiệp vụ, giá trị thật, cùng bảng, và dấu vết trong Oracle (V$SQL, ALL_SOURCE, ALL_TAB_MODIFICATIONS).
- Bước tiếp theo khi được phép dùng AI: (1) thêm embedding đa ngữ (vd `bge-m3`) cho tên/comment cột; (2) LLM local xếp hạng lại top 10 (kiểu Magneto); (3) nạp kho SQL cũ của team kiểu Vanna – SQL cũ là "tài liệu" tốt nhất về cột nào nghĩa là gì.
