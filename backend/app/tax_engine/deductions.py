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
