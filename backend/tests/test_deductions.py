from decimal import Decimal

import pytest

from app.tax_engine.calculator import calculate_old_regime
from app.tax_engine.deductions import compute_80c_group_and_nps


def test_80c_alone_is_capped_at_150000():
    result = compute_80c_group_and_nps(section_80c=200000)
    assert result["group_80c_80ccc_80ccd1_allowed"] == Decimal(150000)
    assert len(result["notes"]) == 1


def test_80c_and_own_nps_share_one_cap():
    # 10 percent of 10L is 1L, so own NPS of 50k is fully counted.
    result = compute_80c_group_and_nps(
        section_80c=150000, nps_own_80ccd_1=50000, basic_plus_da=1000000
    )
    assert result["group_80c_80ccc_80ccd1_allowed"] == Decimal(150000)


def test_own_nps_limited_to_10_percent_of_basic_plus_da():
    result = compute_80c_group_and_nps(
        nps_own_80ccd_1=200000, basic_plus_da=600000
    )
    assert result["group_80c_80ccc_80ccd1_allowed"] == Decimal(60000)


def test_own_nps_with_no_salary_base_is_zero():
    result = compute_80c_group_and_nps(nps_own_80ccd_1=50000)
    assert result["group_80c_80ccc_80ccd1_allowed"] == Decimal(0)


def test_80ccd_1b_capped_at_50000():
    result = compute_80c_group_and_nps(nps_additional_80ccd_1b=80000)
    assert result["nps_80ccd_1b_allowed"] == Decimal(50000)


def test_total_is_group_plus_1b():
    result = compute_80c_group_and_nps(
        section_80c=150000, nps_additional_80ccd_1b=50000
    )
    assert result["total_allowed"] == Decimal(200000)


def test_negative_amount_rejected():
    with pytest.raises(ValueError):
        compute_80c_group_and_nps(section_80c=-1)


def test_feeds_into_old_regime_calculation():
    # Salary 15L, deductions 2L: taxable 12.5L,
    # tax = 12,500 + 100,000 + 75,000 = 187,500, with cess 195,000.
    ded = compute_80c_group_and_nps(
        section_80c=150000, nps_additional_80ccd_1b=50000
    )
    result = calculate_old_regime(1500000, deductions=ded["total_allowed"])
    assert result["total_tax"] == Decimal(195000)


from app.tax_engine.deductions import compute_80d


def test_80d_self_bucket_capped_at_25000():
    result = compute_80d(self_family_premium=30000)
    assert result["total_allowed"] == Decimal(25000)


def test_80d_parents_below_60():
    result = compute_80d(self_family_premium=20000, parents_premium=30000)
    assert result["total_allowed"] == Decimal(45000)  # 20,000 + 25,000


def test_80d_senior_parents_get_50000_bucket():
    result = compute_80d(
        self_family_premium=20000, parents_premium=60000, parent_is_senior=True
    )
    assert result["total_allowed"] == Decimal(70000)  # 20,000 + 50,000


def test_80d_both_senior_hits_one_lakh():
    result = compute_80d(
        self_family_premium=60000,
        parents_premium=60000,
        self_or_spouse_is_senior=True,
        parent_is_senior=True,
    )
    assert result["total_allowed"] == Decimal(100000)


def test_80d_checkup_sits_inside_bucket_cap():
    result = compute_80d(
        self_family_premium=25000, preventive_checkup_self_family=5000
    )
    assert result["total_allowed"] == Decimal(25000)


def test_80d_checkup_fits_when_room_left():
    result = compute_80d(
        self_family_premium=18000, preventive_checkup_self_family=4000
    )
    assert result["total_allowed"] == Decimal(22000)


def test_80d_checkup_capped_at_5000():
    result = compute_80d(preventive_checkup_self_family=8000)
    assert result["total_allowed"] == Decimal(5000)
    assert len(result["notes"]) == 1


def test_80d_checkup_aggregate_split_between_buckets():
    # 4,000 + 4,000 is limited to 5,000 total: 4,000 self and 1,000 parents.
    result = compute_80d(
        preventive_checkup_self_family=4000, preventive_checkup_parents=4000
    )
    assert result["self_family_allowed"] == Decimal(4000)
    assert result["parents_allowed"] == Decimal(1000)
    assert result["total_allowed"] == Decimal(5000)


def test_80d_negative_rejected():
    with pytest.raises(ValueError):
        compute_80d(self_family_premium=-1)


def test_80d_feeds_old_regime_calculation():
    # Salary 10L, 80D 45,000: taxable 9.05L,
    # tax = 12,500 + 81,000 = 93,500, with cess 97,240.
    ded = compute_80d(self_family_premium=20000, parents_premium=30000)
    result = calculate_old_regime(1000000, deductions=ded["total_allowed"])
    assert result["total_tax"] == Decimal(97240)


from app.tax_engine.deductions import compute_80e


def test_80e_has_no_amount_cap():
    result = compute_80e(education_loan_interest_paid=600000, repayment_year=1)
    assert result["total_allowed"] == Decimal(600000)


def test_80e_allowed_in_eighth_year():
    result = compute_80e(education_loan_interest_paid=60000, repayment_year=8)
    assert result["total_allowed"] == Decimal(60000)


def test_80e_not_allowed_after_eight_years():
    result = compute_80e(education_loan_interest_paid=60000, repayment_year=9)
    assert result["total_allowed"] == Decimal(0)
    assert len(result["notes"]) == 1


def test_80e_zero_interest():
    result = compute_80e(education_loan_interest_paid=0, repayment_year=3)
    assert result["total_allowed"] == Decimal(0)


@pytest.mark.parametrize("bad_year", [0, -1, 2.5, True])
def test_80e_invalid_repayment_year_rejected(bad_year):
    with pytest.raises(ValueError):
        compute_80e(education_loan_interest_paid=1000, repayment_year=bad_year)


def test_80e_negative_interest_rejected():
    with pytest.raises(ValueError):
        compute_80e(education_loan_interest_paid=-1)


def test_80e_feeds_old_regime_calculation():
    # Salary 10L, 80E 1L: taxable 8.5L,
    # tax = 12,500 + 70,000 = 82,500, with cess 85,800.
    ded = compute_80e(education_loan_interest_paid=100000, repayment_year=2)
    result = calculate_old_regime(1000000, deductions=ded["total_allowed"])
    assert result["total_tax"] == Decimal(85800)


from app.tax_engine.calculator import calculate_new_regime
from app.tax_engine.deductions import compute_80ccd_2


def test_80ccd2_new_regime_cap_is_14_percent():
    result = compute_80ccd_2(
        regime="new", employer_nps_contribution=100000, basic_plus_da=500000
    )
    assert result["total_allowed"] == Decimal(70000)


def test_80ccd2_old_regime_cap_is_10_percent():
    result = compute_80ccd_2(
        regime="old", employer_nps_contribution=100000, basic_plus_da=500000
    )
    assert result["total_allowed"] == Decimal(50000)


def test_80ccd2_government_employee_gets_14_percent_in_old_regime():
    result = compute_80ccd_2(
        regime="old",
        employer_nps_contribution=100000,
        basic_plus_da=500000,
        is_government_employee=True,
    )
    assert result["total_allowed"] == Decimal(70000)


def test_80ccd2_under_cap_is_fully_allowed():
    for regime in ("old", "new"):
        result = compute_80ccd_2(
            regime=regime, employer_nps_contribution=40000, basic_plus_da=500000
        )
        assert result["total_allowed"] == Decimal(40000)


def test_80ccd2_no_salary_base_gives_zero():
    result = compute_80ccd_2(employer_nps_contribution=50000)
    assert result["total_allowed"] == Decimal(0)


def test_80ccd2_invalid_regime_rejected():
    with pytest.raises(ValueError):
        compute_80ccd_2(regime="other")


def test_80ccd2_negative_rejected():
    with pytest.raises(ValueError):
        compute_80ccd_2(employer_nps_contribution=-1)


def test_80ccd2_warns_above_aggregate_limit():
    result = compute_80ccd_2(
        regime="new", employer_nps_contribution=800000, basic_plus_da=10000000
    )
    assert result["total_allowed"] == Decimal(800000)
    assert len(result["notes"]) == 1


def test_new_regime_employer_nps_enters_rebate_zone():
    # Salary 13L: taxable 12.25L, relief leaves tax 25,000, with cess 26,000.
    assert calculate_new_regime(1300000)["total_tax"] == Decimal(26000)
    # With 60,000 employer NPS: taxable 11.65L, slab tax 26,500, fully rebated.
    result = calculate_new_regime(1300000, deductions=60000)
    assert result["taxable_income"] == Decimal(1165000)
    assert result["total_tax"] == Decimal(0)


def test_new_regime_deductions_capped_at_income():
    result = calculate_new_regime(100000, deductions=50000)
    assert result["deductions_allowed"] == Decimal(25000)
    assert result["total_tax"] == Decimal(0)
    assert len(result["warnings"]) == 1


def test_old_regime_with_employer_nps():
    # Salary 15L, 50,000 employer NPS: taxable 14L,
    # tax = 12,500 + 100,000 + 120,000 = 232,500, with cess 241,800.
    ded = compute_80ccd_2(
        regime="old", employer_nps_contribution=50000, basic_plus_da=600000
    )
    result = calculate_old_regime(1500000, deductions=ded["total_allowed"])
    assert result["total_tax"] == Decimal(241800)
