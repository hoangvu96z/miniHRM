"""Pure payroll arithmetic. No database, no AI. All money is Decimal rounded to whole VND.

LEGAL NUMBERS BELOW MUST BE REVIEWED BY AN ACCOUNTANT before real use.
"""

from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, Field

# --- NEEDS ACCOUNTANT REVIEW -------------------------------------------------
# Personal income tax (PIT) for resident employees, monthly taxable income, marginal rates.
# These are the 2026 5-step rates (5/10/20/30/35%) and must be verified against the
# current law before use. Each tuple: (upper bound of the bracket in VND, rate). None = no cap.
PIT_BRACKETS: list[tuple[Decimal | None, Decimal]] = [
    (Decimal(10_000_000), Decimal("0.05")),
    (Decimal(30_000_000), Decimal("0.10")),
    (Decimal(60_000_000), Decimal("0.20")),
    (Decimal(100_000_000), Decimal("0.30")),
    (None, Decimal("0.35")),
]
PERSONAL_DEDUCTION = Decimal(15_500_000)  # per month, taxpayer
DEPENDANT_DEDUCTION = Decimal(6_200_000)  # per month, each registered dependant
# Employee share of social (8%) + health (1.5%) + unemployment (1%) insurance.
EMPLOYEE_INSURANCE_RATE = Decimal("0.105")
# Contributions are capped at 20x the statutory base salary (lương cơ sở). NEEDS ACCOUNTANT REVIEW:
# 2,340,000 VND/month from 01/07/2024. Set to the current figure; None disables the cap.
BASE_SALARY_REFERENCE: Decimal | None = Decimal("2340000")
INSURANCE_CAP_MULTIPLIER = Decimal("20")
# -----------------------------------------------------------------------------

ZERO = Decimal(0)


def vnd(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_HALF_UP)


class Line(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(ge=0)
    taxable: bool = True


def progressive_pit(taxable_income: Decimal) -> Decimal:
    """Marginal progressive tax on monthly taxable income."""
    if taxable_income <= 0:
        return ZERO
    tax, lower = ZERO, ZERO
    for upper, rate in PIT_BRACKETS:
        top = taxable_income if upper is None else min(taxable_income, upper)
        if top > lower:
            tax += (top - lower) * rate
        if upper is None or taxable_income <= upper:
            break
        lower = upper
    return vnd(tax)


class PayInput(BaseModel):
    base_salary: Decimal
    standard_days: Decimal
    actual_days: Decimal
    allowances: list[Line] = Field(default_factory=list)
    deductions: list[Line] = Field(default_factory=list)
    insurance_salary: Decimal
    dependants: int = 0


class PayResult(BaseModel):
    base_pay: Decimal
    allowances_total: Decimal
    deductions_total: Decimal
    insurance: Decimal
    taxable_income: Decimal
    pit: Decimal
    net_pay: Decimal


def compute(p: PayInput) -> PayResult:
    """net = base / standard_days * actual_days + allowances - deductions - insurance - PIT.

    Taxable income = base pay + taxable allowances - insurance - personal deduction
    - dependants * dependant deduction (floored at 0). Recurring deductions are taken
    from net pay after tax.
    """
    if p.standard_days <= 0:
        raise ValueError("standard_days must be positive")
    # Multiply before dividing so the result is not off by rounding.
    base_pay = vnd(p.base_salary * p.actual_days / p.standard_days)
    allowances_total = vnd(sum((a.amount for a in p.allowances), ZERO))
    taxable_allowances = vnd(sum((a.amount for a in p.allowances if a.taxable), ZERO))
    deductions_total = vnd(sum((d.amount for d in p.deductions), ZERO))
    insured = p.insurance_salary
    if BASE_SALARY_REFERENCE is not None:
        insured = min(insured, BASE_SALARY_REFERENCE * INSURANCE_CAP_MULTIPLIER)
    insurance = vnd(insured * EMPLOYEE_INSURANCE_RATE)
    taxable = base_pay + taxable_allowances - insurance - PERSONAL_DEDUCTION
    taxable -= DEPENDANT_DEDUCTION * p.dependants
    taxable_income = max(ZERO, vnd(taxable))
    pit = progressive_pit(taxable_income)
    net = base_pay + allowances_total - deductions_total - insurance - pit
    return PayResult(
        base_pay=base_pay,
        allowances_total=allowances_total,
        deductions_total=deductions_total,
        insurance=insurance,
        taxable_income=taxable_income,
        pit=pit,
        net_pay=vnd(net),
    )
