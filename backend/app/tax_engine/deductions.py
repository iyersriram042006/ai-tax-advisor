from decimal import Decimal

from app.tax_engine.calculator import _to_decimal
from app.tax_engine.rules_loader import load_rules


def compute_80c_group_and_nps(
    financial_year: str = "2026-27",
    section_80c=0,
    section_80ccc=0,
    nps_own_80ccd_1=0,
    nps_additional_80ccd_1b=0,
    basic_plus_da=0,
) -> dict:
    """Old regime deductions under 80C, 80CCC, 80CCD(1) and 80CCD(1B).

    basic_plus_da is the annual basic salary plus dearness allowance, used
    for the 10 percent limit on the employee's own NPS contribution.
    The caller is responsible for confirming each investment is eligible.
    """
    rules = load_rules(financial_year)
    limits = rules["old_regime"]["deduction_limits"]

    c80c = _to_decimal(section_80c, "section_80c")
    c80ccc = _to_decimal(section_80ccc, "section_80ccc")
    nps_own = _to_decimal(nps_own_80ccd_1, "nps_own_80ccd_1")
    nps_extra = _to_decimal(nps_additional_80ccd_1b, "nps_additional_80ccd_1b")
    salary_base = _to_decimal(basic_plus_da, "basic_plus_da")

    notes = []

    nps_own_cap = salary_base * limits["section_80ccd_1_percent_of_salary"]
    nps_own_allowed = min(nps_own, nps_own_cap)
    if nps_own > nps_own_allowed:
        notes.append(
            "Own NPS contribution under 80CCD(1) is limited to 10 percent "
            "of basic plus DA."
        )

    group_claimed = c80c + c80ccc + nps_own_allowed
    group_allowed = min(group_claimed, Decimal(limits["section_80c_group_cap"]))
    if group_claimed > group_allowed:
        notes.append(
            "80C, 80CCC and 80CCD(1) together are limited to the group cap."
        )

    nps_extra_allowed = min(nps_extra, Decimal(limits["section_80ccd_1b_cap"]))
    if nps_extra > nps_extra_allowed:
        notes.append("80CCD(1B) additional NPS deduction is limited to its cap.")

    return {
        "group_80c_80ccc_80ccd1_allowed": group_allowed,
        "nps_80ccd_1b_allowed": nps_extra_allowed,
        "total_allowed": group_allowed + nps_extra_allowed,
        "notes": notes,
    }


def compute_80d(
    financial_year: str = "2026-27",
    self_family_premium=0,
    parents_premium=0,
    preventive_checkup_self_family=0,
    preventive_checkup_parents=0,
    self_or_spouse_is_senior=False,
    parent_is_senior=False,
) -> dict:
    """Old regime health insurance deduction under section 80D.

    Two buckets: self, spouse and children; and parents. Preventive
    check-ups are limited to 5000 in aggregate and sit inside the buckets.
    Premiums must be paid by a mode other than cash (not verified here).
    Not supported yet: uninsured senior medical expenditure, HUF claims.
    """
    rules = load_rules(financial_year)
    limits = rules["old_regime"]["deduction_limits"]["section_80d"]

    prem_self = _to_decimal(self_family_premium, "self_family_premium")
    prem_parents = _to_decimal(parents_premium, "parents_premium")
    pre_self = _to_decimal(
        preventive_checkup_self_family, "preventive_checkup_self_family"
    )
    pre_parents = _to_decimal(
        preventive_checkup_parents, "preventive_checkup_parents"
    )

    def bucket_cap(is_senior):
        key = "cap_senior" if is_senior else "cap_below_60"
        return Decimal(limits[key])

    self_cap = bucket_cap(self_or_spouse_is_senior)
    parents_cap = bucket_cap(parent_is_senior)
    notes = []

    # Check-ups: 5000 in aggregate, filled into the self bucket first.
    preventive_cap = Decimal(limits["preventive_checkup_cap"])
    preventive_total = min(pre_self + pre_parents, preventive_cap)
    if pre_self + pre_parents > preventive_cap:
        notes.append(
            "Preventive check-up deduction is limited to 5000 in aggregate."
        )
    pre_self_used = min(pre_self, preventive_total)
    pre_parents_used = preventive_total - pre_self_used

    self_claim = prem_self + pre_self_used
    self_allowed = min(self_claim, self_cap)
    if self_claim > self_allowed:
        notes.append("Self and family claim was limited to the bucket cap.")

    parents_claim = prem_parents + pre_parents_used
    parents_allowed = min(parents_claim, parents_cap)
    if parents_claim > parents_allowed:
        notes.append("Parents claim was limited to the bucket cap.")

    total = min(self_allowed + parents_allowed, Decimal(limits["overall_cap"]))

    return {
        "self_family_allowed": self_allowed,
        "parents_allowed": parents_allowed,
        "total_allowed": total,
        "notes": notes,
    }


def compute_80e(
    financial_year: str = "2026-27",
    education_loan_interest_paid=0,
    repayment_year=1,
) -> dict:
    """Old regime deduction for education loan interest under section 80E.

    repayment_year is 1 for the year interest repayment begins, 2 for the
    next year, and so on. The full interest is allowed for up to 8 years.
    The caller must confirm the loan is for higher education, from an
    eligible lender, for self, spouse, children or a ward.
    """
    rules = load_rules(financial_year)
    max_years = rules["old_regime"]["deduction_limits"]["section_80e"]["max_years"]

    interest = _to_decimal(education_loan_interest_paid, "education_loan_interest_paid")
    if (
        isinstance(repayment_year, bool)
        or not isinstance(repayment_year, int)
        or repayment_year < 1
    ):
        raise ValueError("repayment_year must be a whole number, 1 or more")

    notes = []
    allowed = interest
    if repayment_year > max_years:
        allowed = Decimal(0)
        notes.append(
            "Deduction is available for only " + str(max_years)
            + " years from the year repayment began."
        )

    return {"total_allowed": allowed, "notes": notes}


def compute_80ccd_2(
    financial_year: str = "2026-27",
    regime: str = "new",
    employer_nps_contribution=0,
    basic_plus_da=0,
    is_government_employee: bool = False,
) -> dict:
    """Deduction for the employer's NPS contribution under 80CCD(2).

    Available in both regimes. The limit is a percentage of basic plus DA:
    14 percent in the new regime or for government employees, otherwise
    10 percent. It sits outside the 1.5 lakh and 2 lakh NPS limits.
    The caller passes salary_income that already includes this contribution.
    """
    if regime not in ("old", "new"):
        raise ValueError("regime must be 'old' or 'new'")
    rules = load_rules(financial_year)
    nps = rules["employer_nps"]

    contribution = _to_decimal(employer_nps_contribution, "employer_nps_contribution")
    salary_base = _to_decimal(basic_plus_da, "basic_plus_da")

    if is_government_employee:
        percent = nps["percent_of_salary_government"]
    elif regime == "new":
        percent = nps["percent_of_salary_new_regime"]
    else:
        percent = nps["percent_of_salary_old_regime_other"]

    cap = salary_base * percent
    allowed = min(contribution, cap)

    notes = []
    if contribution > allowed:
        notes.append(
            "Employer NPS contribution is limited to a percentage of basic plus DA."
        )
    if contribution > Decimal(nps["aggregate_employer_contribution_limit"]):
        notes.append(
            "Employer contributions to PF, NPS and superannuation above "
            "7.5 lakh in total are taxable as salary. This is not computed here."
        )

    return {"total_allowed": allowed, "cap": cap, "notes": notes}
