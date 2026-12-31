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
