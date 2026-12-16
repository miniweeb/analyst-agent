"""Benchmark colfinder: catalog nhiễu lớn (~2.000 bảng) + 10 BRD x 5 trường có đáp án.
Mô phỏng thực tế: bảng form do bên dev đặt tên tùy tiện (ATTRn, REF, VAL...), nhiều bảng khác có cột
tên 'đẹp' trùng từ điển (decoy), giá trị ví dụ trên ảnh chỉ có ở bảng form + vài bảng master."""
import json
import random
import string

from colfinder.catalog import connect

FIELDS = {  # tên BRD -> (sinh giá trị, kiểu, tên cột "đẹp" làm decoy, tên cột bên dev hay đặt)
    "Mã khách hàng": (lambda r: str(r.randint(1000000, 9999999)), "VARCHAR2", ["CIF", "CLIENT_NO", "CUST_ID"], ["CUST_REF", "KH", "C_NO", "ATTR1", "REF_1"]),
    "Số điện thoại": (lambda r: "09" + "".join(r.choices(string.digits, k=8)), "VARCHAR2", ["MOBILE", "PHONE_NO"], ["SDT", "ATTR2", "CONTACT", "TEL"]),
    "Số thẻ": (lambda r: "412345******" + "".join(r.choices(string.digits, k=4)), "VARCHAR2", ["PAN_MASK", "CARD_NO"], ["CARD_REF", "ATTR3", "THE"]),
    "Số tiền đề nghị": (lambda r: str(r.randint(1, 500) * 1_000_000), "NUMBER", ["AMOUNT", "TXN_AMT"], ["AMT", "VAL1", "SO_TIEN_DN"]),
    "Chi nhánh": (lambda r: "VN" + str(r.randint(1, 99)).zfill(3), "VARCHAR2", ["BRANCH_CODE", "BRN_CD"], ["BR", "DV", "UNIT_CD"]),
    "Số giấy tờ": (lambda r: "0" + "".join(r.choices(string.digits, k=11)), "VARCHAR2", ["ID_NO", "LEGAL_ID"], ["GTTT", "ATTR4", "DOC"]),
    "Mã giao dịch": (lambda r: "FT" + "".join(r.choices(string.digits, k=10)), "VARCHAR2", ["TXN_ID", "TRANS_REF"], ["REF_NO2", "MA_GD", "ATTR5"]),
    "Người tạo": (lambda r: "user" + str(r.randint(1, 300)), "VARCHAR2", ["CREATED_BY", "MAKER"], ["NGUOI_TAO", "USR", "MAKER"]),
}
NOISE_COLS = ["ID", "STATUS", "REMARK", "DESC1", "FLAG", "SEQ", "VERSION", "UPD_DT", "TYPE_CD", "NOTE", "X1", "X2"]


def build(path, n_tables=2000, seed=1, kho=False):
    r = random.Random(seed)
    db = connect(path)
    db.execute("DELETE FROM cols")
    db.execute("DELETE FROM confirmed")
    rows, truth = [], []

    def add(o, t, cols, n_rows):
        for i, (c, ty, ln, cm, s) in enumerate(cols):
            rows.append((o, t, c, ty, ln, "Y", None, n_rows, "2026-12-01", cm, None, int(i == 0), None, json.dumps(s)))

    # bảng nhiễu: dùng cả tên "đẹp" để làm decoy, giá trị khác ví dụ
    for i in range(n_tables):
        cols = [(c, "VARCHAR2", 50, None, [str(r.randint(1, 99))]) for c in r.sample(NOISE_COLS, 5)]
        for name, (gen, ty, nice, _) in r.sample(list(FIELDS.items()), r.randint(0, 3)):
            cols.append((r.choice(nice), ty, 30, None, [gen(r) for _ in range(3)]))
        add(r.choice(["CORE", "DWH", "STG", "APP", "RPT"]), f"T_{i:04d}_{r.choice(['BK', 'TMP', 'HIS', 'X', 'D'])}",
            list({c[0]: c for c in cols}.values()), r.choice([0, 100, 10_000, 1_000_000]))
    # 10 BRD: mỗi BRD 1 bảng form (tên cột bên dev) + giá trị ví dụ cũng có ở 1 bảng master có tên đẹp
    brds = []
    for b in range(10):
        chosen = r.sample(list(FIELDS), 5)
        form_cols, fields = [("REQ_ID", "NUMBER", 22, None, ["1"])], []
        master_cols = [("ID", "NUMBER", 22, None, ["1"])]
        for f in chosen:
            gen, ty, nice, dev = FIELDS[f]
            col = r.choice(dev)
            while any(col == c[0] for c in form_cols):
                col = col + "_X"
            vals = [gen(r) for _ in range(10)]
            form_cols.append((col, ty, 200 if col.startswith("ATTR") else 30, None, vals))
            if r.random() < 0.6:  # giá trị cũng có ở bảng master -> gây nhầm
                master_cols.append((r.choice(nice), ty, 30, None, vals[:3]))
            fields.append({"ten": f, "vi_du": vals[0]} if r.random() < 0.8 else {"ten": f})
            truth.append({"brd": b, "ten": f, "dung": f"APP.FRM_{b:02d}.{col}"})
        if kho:  # tên tiếng Việt viết tắt + bảng lịch sử cùng cấu trúc, cùng giá trị
            vn = {"Mã khách hàng": "MA_KH", "Số điện thoại": "SDT", "Số tiền đề nghị": "SO_TIEN", "Chi nhánh": "MA_CN",
                  "Số giấy tờ": "SO_GTTT", "Mã giao dịch": "MA_GD", "Người tạo": "NGUOI_TAO", "Số thẻ": "SO_THE"}
            for i, f in enumerate(chosen):
                if r.random() < 0.5:
                    old = form_cols[i + 1][0]
                    form_cols[i + 1] = (vn[f],) + form_cols[i + 1][1:]
                    for t in truth:
                        if t["brd"] == b and t["ten"] == f:
                            t["dung"] = f"APP.FRM_{b:02d}.{vn[f]}"
            add("APP", f"FRM_{b:02d}_HIS", form_cols, 3_000_000)
        add("APP", f"FRM_{b:02d}", form_cols, 50_000)
        add("CORE", f"MASTER_{b:02d}", list({c[0]: c for c in master_cols}.values()), 2_000_000)
        brds.append(fields)
    db.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    db.commit()
    return brds, truth
