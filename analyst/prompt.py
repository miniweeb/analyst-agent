"""Đóng gói 1 file prompt duy nhất (quy tắc + từ điển + FACTS + nhiệm vụ) để dán/đính kèm vào Copilot Chat
hoặc gửi cho LLM qua API."""
from .facts import FactBook
from .numfmt import fmt_value

RULES = """Bạn là chuyên viên phân tích giám sát giao dịch thẻ. Quy tắc BẮT BUỘC:
1. CHỈ dùng con số có trong mục FACTS. KHÔNG tự tính thêm (không cộng, chia, so sánh "gấp X lần", không làm tròn khác đi quá 2 chữ số thập phân).
2. Mỗi nhận xét là 1 gạch đầu dòng, cuối dòng ghi mã FACT làm dẫn chứng, ví dụ: [F005] hoặc [F005, F012].
3. Số trong dòng phải lấy từ đúng FACT được trích dẫn ở dòng đó.
4. Không có FACT nào trả lời được thì ghi rõ: "Không có dữ liệu để kết luận về ...". Không suy đoán.
5. Nếu có FACT nhóm "Không có dữ liệu" thì phải nói rõ "không có dữ liệu" cho phần đó. Nếu có FACT nhóm "Giới hạn của dữ liệu" (câu hỏi về nguyên nhân/dự báo) thì phải nói rõ "không đủ dữ liệu để kết luận", không suy đoán nguyên nhân hay dự báo; chỉ nêu số liệu đi kèm làm gợi ý kiểm tra. KHÔNG viết câu khẳng định "do…/vì…/nguyên nhân là…" hay "sẽ…/dự kiến…/tháng sau…"; nếu muốn nêu giả thuyết thì phải bắt đầu bằng "Có thể…" hoặc "Cần kiểm tra…".
6. Nếu có FACT "CẢNH BÁO DỮ LIỆU" thì phải nêu ở đầu câu trả lời vì có thể làm sai kết luận.
7. Định dạng số kiểu Việt Nam: 1.234.567 ; 12,5% ; có thể viết 12,35 tỷ. Giữ nguyên mã KH/ĐVCNT/chi nhánh; mã và số phải đúng của kỳ/đối tượng trong FACT trích dẫn (không lấy số kỳ trước gán cho kỳ này).
8. Tiếng Việt, ngắn gọn, đi thẳng vào số liệu. Không mở bài, không kết luận chung chung."""

BRIEF_TASK = """NHIỆM VỤ: Viết BRIEF cho trang báo cáo trên, đúng cấu trúc:
## Điểm chính (tối đa 5 dòng, quan trọng nhất trước)
## Xu hướng
## Rủi ro / cảnh báo (nêu đối tượng cụ thể, mức độ, có tái diễn không)
## Chất lượng dữ liệu
## Đề xuất kiểm tra tiếp (chỉ dựa trên FACT, mỗi dòng vẫn phải có mã FACT)"""


def dictionary(spec) -> str:
    lines = ["| Mã | Tên | Công thức | Đơn vị |", "|---|---|---|---|"]
    for k, ct in spec["chi_tieu"].items():
        lines.append(f"| {k} | {ct['ten']} | {ct.get('cong_thuc', ct['agg'])} | {ct.get('don_vi', '')} |")
    lines += ["", "Ngưỡng cảnh báo:"]
    for r in spec["canh_bao"]:
        ct = spec["chi_tieu"][r["chi_tieu"]]
        lines.append(f"- {r['ma']} [{r['muc']}] {r['mo_ta']}: {r['chi_tieu']} {r['op']} {fmt_value(r['nguong'], ct.get('don_vi', ''))}")
    lines.append(f"- Biến động mạnh: thay đổi so với kỳ trước từ ±{spec['bien_dong_nguong']}%")
    return "\n".join(lines)


def build_pack(spec, fb: FactBook, question: str | None = None) -> str:
    task = BRIEF_TASK if not question else (
        f"NHIỆM VỤ: Trả lời câu hỏi sau, chỉ dựa vào FACTS:\n\"{question}\"\n"
        "Trả lời dạng gạch đầu dòng, mỗi dòng có mã FACT. Câu đầu tiên trả lời thẳng câu hỏi.")
    return "\n\n".join([
        "# QUY TẮC", RULES,
        f"# TỪ ĐIỂN CHỈ TIÊU – {spec['ma']} ({spec['ten']})", dictionary(spec),
        fb.to_markdown(),
        "# " + task,
    ])
