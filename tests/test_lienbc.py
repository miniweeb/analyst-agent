import pandas as pd
from analyst.lienbc import chi_nhanh_nong


def test_lienbc():
    a = pd.DataFrame({"KY": ["K1"] * 3, "CHI_NHANH": ["A", "A", "B"], "MA_KH": [1, 2, 3], "SO_LAN_HIT": [1, 1, 1]})
    b = pd.DataFrame({"KY": ["K1"] * 2, "CHI_NHANH": ["A", "C"], "MA_DVCNT": [1, 2], "SO_GD": [100, 50], "SO_GD_TU_CHOI": [5, 0]})
    df, f = chi_nhanh_nong(a, b)
    assert df.index[0] == "A" and df.loc["A", "TY_LE_TU_CHOI"] == 5.0 and "[L01]" in f[0]


def test_cli_lienbc(capsys):
    from analyst.cli import main
    main(["lienbc", "--top", "1"])
    assert "[L01]" in capsys.readouterr().out


def test_verify_lienbc():
    import pandas as pd
    from analyst.lienbc import factbook
    from analyst.verify import verify
    rd = lambda n: pd.read_csv(f"data/sample/{n}.csv", encoding="utf-8-sig", dtype={"KY": str})
    fb = factbook(rd("BC01"), rd("BC01A"), top=1)
    assert verify("DN01 có 25 KH hit rule [F001].", fb)["ok"]
    assert not verify("DN01 có 27 KH hit rule [F001].", fb)["ok"]


def test_cli_pack(capsys):
    from analyst.cli import main
    main(["lienbc", "--top", "1", "--pack", "Chi nhánh nào?"])
    out = capsys.readouterr().out
    assert "[F001]" in out and "Chi nhánh nào?" in out


def test_lienbc_xu_huong():
    import pandas as pd
    from analyst.lienbc import factbook
    from analyst.verify import verify
    rd = lambda n: pd.read_csv(f"data/sample/{n}.csv", encoding="utf-8-sig", dtype={"KY": str})
    fb = factbook(rd("BC01"), rd("BC01A"), top=2)
    f = [x for x in fb.facts if x.nhom == "XU_HUONG" and "HCM01" in x.noi_dung][0]
    assert f.huong == "tang" and verify(f"HCM01: KH hit rule tăng 38,5% [{f.id}]", fb)["ok"]
    assert not verify(f"HCM01: KH hit rule giảm 38,5% [{f.id}]", fb)["ok"]
