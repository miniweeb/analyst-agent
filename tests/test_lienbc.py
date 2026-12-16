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
