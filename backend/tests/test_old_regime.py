from decimal import Decimal

import pytest

from app.tax_engine.calculator import calculate_old_regime


@pytest.mark.parametrize(
    "salary, expected_total",
    [
        (0, 0),
        (550000, 0),  # taxable exactly 5L, rebate wipes tax
        (560000, 15080),  # taxable 5.10L, rebate lost (no marginal relief)
        (1000000, 106600),
        (1500000, 257400),
    ],
)
def test_old_regime_no_deductions(salary, expected_total):
    result = calculate_old_regime(salary)
    assert result["total_tax"] == Decimal(expected_total)


@pytest.mark.parametrize(
    "salary, deductions, expected_total",
    [
        (1500000, 150000, 210600),
        (1000000, 200000, 65000),
    ],
)
def test_old_regime_with_deductions(salary, deductions, expected_total):
    result = calculate_old_regime(salary, deductions=deductions)
    assert result["total_tax"] == Decimal(expected_total)


def test_old_regime_non_salaried_no_standard_deduction():
    result = calculate_old_regime(1000000, is_salaried=False)
    assert result["standard_deduction"] == 0
    assert result["total_tax"] == Decimal(117000)


def test_deductions_are_capped_at_income():
    result = calculate_old_regime(300000, deductions=500000)
    assert result["deductions_allowed"] == Decimal(250000)
    assert result["taxable_income"] == Decimal(0)
    assert result["total_tax"] == Decimal(0)
    assert len(result["warnings"]) == 1


def test_negative_deductions_rejected():
    with pytest.raises(ValueError):
        calculate_old_regime(1000000, deductions=-1)


@pytest.mark.parametrize("year", ["2025-26", "2026-27"])
def test_old_regime_both_supported_years(year):
    result = calculate_old_regime(1000000, financial_year=year)
    assert result["total_tax"] == Decimal(106600)
