from decimal import Decimal

from app.tax_engine.rules_loader import load_rules

SURCHARGE_THRESHOLD = Decimal("5000000")


def _to_decimal(value, name: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except Exception:
        raise ValueError(name + " must be a number")
    if not number.is_finite():
        raise ValueError(name + " must be a finite number")
    if number < 0:
        raise ValueError(name + " cannot be negative")
    return number


def compute_slab_tax(taxable_income: Decimal, slabs: list) -> tuple:
    """Return (total_tax, breakdown) by applying each slab to its portion."""
    lower = Decimal(0)
    total = Decimal(0)
    breakdown = []
    for slab in slabs:
        upper = slab["upto"]
        if upper is None:
            top = taxable_income
        else:
            top = min(taxable_income, Decimal(upper))
        amount = top - lower
        if amount > 0:
            tax = amount * slab["rate"]
            breakdown.append(
                {
                    "from": lower,
                    "to": top,
                    "rate": slab["rate"],
                    "amount_in_slab": amount,
                    "tax": tax,
                }
            )
            total += tax
        if upper is None or taxable_income <= Decimal(upper):
            break
        lower = Decimal(upper)
    return total, breakdown


def calculate_new_regime(
    salary_income,
    financial_year: str = "2026-27",
    is_salaried: bool = True,
    deductions=0,
) -> dict:
    """New regime tax for a person whose only income is salary income.

    salary_income is the taxable salary before standard deduction
    (not CTC). Returns every intermediate step for inspection.
    """
    rules = load_rules(financial_year)
    regime = rules["new_regime"]
    salary = _to_decimal(salary_income, "salary_income")

    standard_deduction = Decimal(0)
    if is_salaried:
        standard_deduction = min(
            Decimal(regime["standard_deduction_salaried"]), salary
        )
    income_after_standard = salary - standard_deduction
    claimed = _to_decimal(deductions, "deductions")
    deductions_allowed = min(claimed, income_after_standard)
    taxable_income = income_after_standard - deductions_allowed

    slab_tax, breakdown = compute_slab_tax(taxable_income, regime["slabs"])

    rebate_rules = regime["rebate_87a"]
    income_limit = Decimal(rebate_rules["income_limit"])
    rebate = Decimal(0)
    marginal_relief = Decimal(0)
    if taxable_income <= income_limit:
        rebate = min(slab_tax, Decimal(rebate_rules["max_rebate"]))
    elif rebate_rules["marginal_relief"]:
        # Official formula: tax payable cannot exceed income above the limit.
        excess_income = taxable_income - income_limit
        if slab_tax > excess_income:
            marginal_relief = slab_tax - excess_income

    tax_after_relief = slab_tax - rebate - marginal_relief
    cess = tax_after_relief * rules["cess_rate"]
    total_tax = tax_after_relief + cess

    warnings = []
    if claimed > deductions_allowed:
        warnings.append(
            "Deductions claimed exceed income after standard deduction, "
            "so they were limited."
        )
    if taxable_income > SURCHARGE_THRESHOLD:
        warnings.append(
            "Taxable income exceeds 50 lakh. Surcharge applies but is not "
            "implemented yet, so this result is incomplete."
        )

    return {
        "financial_year": financial_year,
        "regime": "new",
        "salary_income": salary,
        "standard_deduction": standard_deduction,
        "taxable_income": taxable_income,
        "slab_breakdown": breakdown,
        "slab_tax": slab_tax,
        "rebate_87a": rebate,
        "marginal_relief": marginal_relief,
        "deductions_claimed": claimed,
        "deductions_allowed": deductions_allowed,
        "tax_after_relief": tax_after_relief,
        "cess": cess,
        "total_tax": total_tax,
        "warnings": warnings,
    }


def calculate_old_regime(
    salary_income,
    financial_year: str = "2026-27",
    is_salaried: bool = True,
    deductions=0,
) -> dict:
    """Old regime tax for a resident below 60 whose only income is salary.

    deductions is a single pre-validated total (Chapter VI-A etc.).
    Per-section limits are added in a later step.
    """
    rules = load_rules(financial_year)
    regime = rules["old_regime"]
    salary = _to_decimal(salary_income, "salary_income")
    claimed = _to_decimal(deductions, "deductions")

    standard_deduction = Decimal(0)
    if is_salaried:
        standard_deduction = min(
            Decimal(regime["standard_deduction_salaried"]), salary
        )
    income_after_standard = salary - standard_deduction

    # Deductions cannot take taxable income below zero.
    deductions_allowed = min(claimed, income_after_standard)
    taxable_income = income_after_standard - deductions_allowed

    slab_tax, breakdown = compute_slab_tax(taxable_income, regime["slabs"])

    # Old regime rebate: no marginal relief, so it disappears above the limit.
    rebate_rules = regime["rebate_87a"]
    rebate = Decimal(0)
    if taxable_income <= Decimal(rebate_rules["income_limit"]):
        rebate = min(slab_tax, Decimal(rebate_rules["max_rebate"]))

    tax_after_rebate = slab_tax - rebate
    cess = tax_after_rebate * rules["cess_rate"]
    total_tax = tax_after_rebate + cess

    warnings = []
    if claimed > deductions_allowed:
        warnings.append(
            "Deductions claimed exceed income after standard deduction, "
            "so they were limited."
        )
    if taxable_income > SURCHARGE_THRESHOLD:
        warnings.append(
            "Taxable income exceeds 50 lakh. Surcharge applies but is not "
            "implemented yet, so this result is incomplete."
        )

    return {
        "financial_year": financial_year,
        "regime": "old",
        "salary_income": salary,
        "standard_deduction": standard_deduction,
        "deductions_claimed": claimed,
        "deductions_allowed": deductions_allowed,
        "taxable_income": taxable_income,
        "slab_breakdown": breakdown,
        "slab_tax": slab_tax,
        "rebate_87a": rebate,
        "tax_after_relief": tax_after_rebate,
        "cess": cess,
        "total_tax": total_tax,
        "warnings": warnings,
    }
