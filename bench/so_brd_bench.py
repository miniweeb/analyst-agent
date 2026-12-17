"""Bench so-brd: sinh cặp BRD/SQL giả (tên cột viết tắt kiểu Oracle), cài trường BRD thiếu trong SQL
và cột SQL thừa, đo tỷ lệ ghép đúng và tỷ lệ phát hiện đúng thiếu/thừa. Chạy: python -m bench.so_brd_bench"""
import random

from colfinder import thietke

# (nhãn BRD, các alias cột hay gặp)
MAU = [("Mã khách hàng", ["MA_KH", "MaKH", "CIF"]), ("Tên khách hàng", ["TEN_KH", "CUST_NAME"]),
       ("Số điện thoại", ["SDT", "SO_DT"]), ("Số thẻ", ["SO_THE", "PAN_MASK"]), ("Chi nhánh", ["MA_CN", "CHI_NHANH"]),
       ("Số tiền", ["SO_TIEN", "AMT"]), ("Ngày giao dịch", ["NGAY_GD", "TXN_DATE"]),
       ("Số tài khoản", ["SO_TK", "ACCT_NO"]), ("Hạn mức", ["HAN_MUC", "HM"]), ("Người tạo", ["NGUOI_TAO"]),
       ("Trạng thái", ["TRANG_THAI", "STATUS"]), ("Mã đơn vị chấp nhận thẻ", ["MA_DVCNT", "MID"])]

# Bộ khó: tên cột kiểu tiếng Anh viết tắt, không có sẵn trong từ điển đồng nghĩa
KHO = [("Mã khách hàng", ["CUST_REF"]), ("Tên khách hàng", ["CLI_NM"]), ("Số điện thoại", ["MOBILE"]),
       ("Số thẻ", ["CARD_MSK"]), ("Chi nhánh", ["BR"]), ("Số tiền", ["TXN_VAL"]), ("Ngày giao dịch", ["POST_DT"]),
       ("Số tài khoản", ["ACC_REF"]), ("Hạn mức", ["CR_LMT"]), ("Người tạo", ["MAKER"]),
       ("Trạng thái", ["STS"]), ("Mã đơn vị chấp nhận thẻ", ["MER_REF"])]

# Bộ độc lập: viết sau khi đã chỉnh luật, KHÔNG dùng để chỉnh luật. Chỉ để đo trung thực.
DOC_LAP = [("Mã khách hàng", ["CUSTOMER_KEY", "CLNT_CD"]), ("Tên khách hàng", ["CUSTOMER_FULLNM", "HO_TEN"]),
           ("Số điện thoại", ["PHONE_NUM", "TEL"]), ("Số thẻ", ["CARD_NBR", "MASKED_CARD"]),
           ("Chi nhánh", ["BRANCH", "DEPT_CD"]), ("Số tiền", ["TRX_AMOUNT", "GIA_TRI"]),
           ("Ngày giao dịch", ["TRX_DT", "BUSINESS_DAY"]), ("Số tài khoản", ["ACCOUNT_NBR", "TK"]),
           ("Hạn mức", ["CREDIT_LIMIT", "LIMIT_AMT"]), ("Người tạo", ["CREATED_BY", "USER_ID"]),
           ("Trạng thái", ["STATE", "STAT_CD"]), ("Mã đơn vị chấp nhận thẻ", ["MERCH_CD", "TERMINAL_OWNER"])]

# Bộ độc lập 2: viết sau lần bổ sung abbrev.yaml, chạy đúng một lần, không chỉnh luật theo bộ này.
DOC_LAP_2 = [("Mã khách hàng", ["PARTY_ID", "CUSTNO"]), ("Tên khách hàng", ["PARTY_NAME", "KH_TEN"]),
             ("Số điện thoại", ["CONTACT_PHONE", "MOB_NO"]), ("Số thẻ", ["CRD_NUM", "TOKEN_PAN"]),
             ("Chi nhánh", ["BRCH_ID", "ORG_UNIT"]), ("Số tiền", ["TRANS_AMOUNT", "AMNT"]),
             ("Ngày giao dịch", ["TRANS_DATE", "VAL_DTE"]), ("Số tài khoản", ["ACCNT_ID", "IBAN"]),
             ("Hạn mức", ["CRD_LIMIT", "MAX_AMT"]), ("Người tạo", ["CREATOR", "INPUT_USER"]),
             ("Trạng thái", ["REC_STATUS", "FLAG_ACTIVE"]), ("Mã đơn vị chấp nhận thẻ", ["MRCH_ID", "ACQ_MERCHANT"])]


def chay(n=30, seed=1, mau=MAU):
    r = random.Random(seed)
    dung_ghep = tong_ghep = dung_thieu = tong_thieu = dung_thua = tong_thua = 0
    for _ in range(n):
        chon = r.sample(mau, 7)
        thieu, thua, giu = chon[:1], chon[1:2], chon[2:]  # 1 trường chỉ có ở BRD, 1 cột chỉ có ở SQL
        cot = {nhan: r.choice(a) for nhan, a in giu + thua}
        sql = "SELECT " + ", ".join(f"t.C{i} AS {c}" for i, c in enumerate(cot.values())) + " FROM X.T t"
        brd = [nhan for nhan, _ in thieu + giu]
        khop, ket_thieu, ket_thua = thietke.so_brd(brd, sql)
        dung_ghep += sum(cot.get(t) == c for t, c in khop)
        tong_ghep += len(giu)
        dung_thieu += thieu[0][0] in ket_thieu
        tong_thieu += 1
        dung_thua += cot[thua[0][0]] in ket_thua
        tong_thua += 1
    return dung_ghep / tong_ghep, dung_thieu / tong_thieu, dung_thua / tong_thua


if __name__ == "__main__":
    for ten, mau in (("Tên cột có trong từ điển", MAU), ("Tên cột lạ (bộ khó)", KHO), ("Bộ độc lập 1 (đã thấy trước khi bổ sung viết tắt)", DOC_LAP),
                     ("Bộ độc lập 2", DOC_LAP_2)):
        g, t, h = chay(mau=mau)
        print(f"{ten}: ghép đúng {g:.0%} · phát hiện trường thiếu {t:.0%} · phát hiện cột thừa {h:.0%}")
