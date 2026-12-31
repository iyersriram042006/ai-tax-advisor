import json
import re
from decimal import Decimal
from pathlib import Path

RULES_DIR = Path(__file__).parent / "rules"
FY_PATTERN = re.compile(r"^\d{4}-\d{2}$")


class UnsupportedFinancialYear(ValueError):
    """Raised when no rules file exists for the requested financial year."""


def load_rules(financial_year: str) -> dict:
    # Validate format first so user input can never point to another file.
    if not FY_PATTERN.match(financial_year):
        raise UnsupportedFinancialYear(
            "Financial year must look like '2026-27', got: " + repr(financial_year)
        )
    path = RULES_DIR / ("fy_" + financial_year.replace("-", "_") + ".json")
    if not path.exists():
        raise UnsupportedFinancialYear(
            "No tax rules available for financial year " + financial_year
        )
    with open(path, encoding="utf-8") as f:
        # parse_float=Decimal keeps rates like 0.05 exact.
        return json.load(f, parse_float=Decimal)
