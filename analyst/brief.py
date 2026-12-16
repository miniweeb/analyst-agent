"""Brief tất định, KHÔNG cần AI: ghép trực tiếp từ FACTS. Dùng làm phương án dự phòng
khi AI trả lời không qua được kiểm chứng, hoặc khi chưa được phép dùng AI."""
from .facts import FactBook

SECTIONS = [("Chất lượng dữ liệu", ["CHAT_LUONG"]), ("Không có dữ liệu", ["KHONG_CO_DU_LIEU"]), ("Giới hạn", ["GIOI_HAN"]),
            ("Tổng quan", ["TONG_QUAN"]), ("Xu hướng", ["XU_HUONG"]),
            ("Cơ cấu & biến động", ["CO_CAU"]), ("Rủi ro / cảnh báo", ["RUI_RO"])]


def deterministic_brief(fb: FactBook) -> str:
    loc = ", ".join(f"{k}={v}" for k, v in fb.bo_loc.items()) or "toàn bộ"
    out = [f"# Brief {fb.bc} – {fb.ten_bc} – kỳ {fb.ky} ({loc})", "_Bản tự động không dùng AI._", ""]
    for title, groups in SECTIONS:
        fs = [f for f in fb.facts if f.nhom in groups]
        if fs:
            out += [f"## {title}"] + [f"- {f.noi_dung} [{f.id}]" for f in fs] + [""]
    return "\n".join(out)
