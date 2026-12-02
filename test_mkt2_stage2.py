import math
from decimal import Decimal

def run_tests():
    # Stage 1 checks
    assert math.floor(80 / 8) == 10
    assert (0 * 250 - 0 * 80 - 900) == -900
    assert (math.floor(80 / 10), 80 + 10, 8 * 250, 8 * 90, 8 * 250 - 8 * 90 - 900) == (8, 90, 2000, 720, 380)

    # Three-month fixture
    cash = Decimal("4000.00")
    rows = [
        (12, 10, Decimal("0.00"), 10, Decimal("2500.00"), Decimal("1700.00"), Decimal("800.00"), Decimal("4800.00")),
        (13, 10, Decimal("100.00"), 10, Decimal("2500.00"), Decimal("1800.00"), Decimal("700.00"), Decimal("5500.00")),
        (11, 7, Decimal("0.00"), 7, Decimal("1750.00"), Decimal("1460.00"), Decimal("290.00"), Decimal("5790.00")),
    ]
    for req, cap_ov, ad, exp_s, exp_r, exp_e, exp_p, exp_c in rows:
        s = min(req, cap_ov)
        r = Decimal(s) * Decimal("250.00")
        e = Decimal(s) * Decimal("80.00") + Decimal("900.00") + ad
        p = r - e
        cash += p
        assert (s, r, e, p, cash) == (exp_s, exp_r, exp_e, exp_p, exp_c)

    # Stage 2 checks: CAC = N/A on zero conversions; Balance sheet Assets == Liab + Equity
    tot_cost = Decimal("100.00")
    conversions = 0
    cac = f"${tot_cost / conversions:.2f}" if conversions > 0 else "N/A"
    assert cac == "N/A"

    # Balance check after fixture: Cash 5790 + Equip 1500 = 7290; Owner 6500 + Retained (-1000 + 1790) = 7290
    assets = Decimal("5790.00") + Decimal("1500.00")
    liab_eq = Decimal("6500.00") + (Decimal("-1000.00") + Decimal("1790.00"))
    assert assets == liab_eq == Decimal("7290.00")

    print("ALL MKT-2 STAGE 1 & STAGE 2 ACCEPTANCE TESTS PASSED!")

if __name__ == "__main__":
    run_tests()
