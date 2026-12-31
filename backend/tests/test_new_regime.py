from decimal import Decimal

import pytest

from app.tax_engine.calculator import calculate_new_regime
from app.tax_engine.rules_loader import UnsupportedFinancialYear


@pytest.mark.parametrize(
    "salary, expected_total",
    [
        (0, 0),
        (400000, 0),
        (1200000, 0),  # taxable 11.25L, rebate wipes tax
        (1275000, 0),  # taxable exactly 12L
        (1285000, 10400),  # taxable 12.10L, marginal relief
        (1345000, 72800),  # taxable 12.70L, still inside relief zone
        (1346000, 73476),  # taxable 12.71L, relief just ended
        (1500000, 97500),
        (2000000, 192400),
        (3000000, 475800),
    ],
)
def test_salaried_total_tax(salary, expected_total):
    result = calculate_new_regime(salary)
    assert result["total_tax"] == Decimal(expected_total)


def test_non_salaried_gets_no_standard_deduction():
    result = calculate_new_regime(1300000, is_salaried=False)
    assert result["standard_deduction"] == 0
    assert result["total_tax"] == Decimal(78000)


def test_breakdown_is_available():
    result = calculate_new_regime(1500000)
    assert result["taxable_income"] == Decimal(1425000)
    assert result["slab_tax"] == Decimal(93750)
    assert len(result["slab_breakdown"]) > 0


def test_negative_salary_rejected():
    with pytest.raises(ValueError):
        calculate_new_regime(-1)


def test_non_numeric_salary_rejected():
    with pytest.raises(ValueError):
        calculate_new_regime("abc")


def test_unsupported_year_rejected():
    with pytest.raises(UnsupportedFinancialYear):
        calculate_new_regime(1000000, financial_year="2030-31")


def test_surcharge_warning_for_very_high_income():
    result = calculate_new_regime(6000000)
    assert len(result["warnings"]) == 1


@pytest.mark.parametrize("year", ["2025-26", "2026-27"])
def test_both_supported_years_give_same_known_results(year):
    # Official rates are identical for these two years.
    assert calculate_new_regime(1275000, financial_year=year)["total_tax"] == Decimal(0)
    assert calculate_new_regime(1285000, financial_year=year)["total_tax"] == Decimal(10400)
    assert calculate_new_regime(1500000, financial_year=year)["total_tax"] == Decimal(97500)
