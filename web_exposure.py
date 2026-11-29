"""Illustrative commercial arithmetic, not a damages or enforceability model."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

SCENARIOS={
    "Liability cap comparison": ("Contract value (CAD)", "Assumed liability cap (CAD)"),
    "Early termination": ("Unpaid earned fees (CAD)", "Unrecovered committed costs (CAD)"),
    "Cancellation penalty": ("Applicable fee base (CAD)", "Assumed cancellation percentage"),
    "Automatic renewal": ("Recurring monthly fee (CAD)", "Renewal months"),
    "Deposit forfeiture": ("Deposit amount (CAD)", "Assumed forfeited percentage"),
    "Price escalation": ("Current annual fee (CAD)", "Assumed annual increase percentage"),
    "Indemnity claim": ("Assumed eligible claim (CAD)", "Assumed applicable cap (CAD)"),
}
NOTE="Illustrative user-entered assumptions only. Not a forecast, legal liability, recoverable damages or proof that a cap applies. Check exceptions, exclusions, offsets and other clauses. Do not add scenarios together without checking overlap."

def number(value, maximum):
    try:
        d=Decimal(str(value))
    except (InvalidOperation,ValueError,TypeError):
        raise ValueError("Invalid scenario input") from None
    if not d.is_finite() or not 0<=d<=maximum:
        raise ValueError("Invalid scenario input")
    return d

def money(value):
    return str(value.quantize(Decimal(".01"),rounding=ROUND_HALF_UP))

def calculate_exposure(kind, first, second):
    if kind not in SCENARIOS:
        raise ValueError("Unknown scenario")
    a=number(first,Decimal("1e12"))
    b=number(second,Decimal("1e12"))
    if kind in ("Cancellation penalty","Deposit forfeiture","Price escalation") and b>100:
        raise ValueError("Percentage must be between 0 and 100")
    if kind=="Automatic renewal" and (b!=b.to_integral_value() or not 1<=b<=120):
        raise ValueError("Renewal must be 1–120 whole months")
    if kind=="Liability cap comparison":
        if a<=0:
            raise ValueError("Contract value must be positive")
        return {"label":"Assumed cap as percentage of contract value","value":money(b/a*100),"unit":"%","note":NOTE}
    if kind=="Early termination":
        value=a+b
        label="Illustrative gross fees and costs at stake"
    elif kind=="Automatic renewal":
        value=a*b
        label="Illustrative renewal commitment"
    elif kind=="Indemnity claim":
        value=min(a,b)
        label="Illustrative claim amount if the assumed cap applies"
    else:
        value=a*b/100
        label="Illustrative incremental amount" if kind=="Price escalation" else "Illustrative amount at stake"
    return {"label":label,"value":money(value),"unit":"CAD","note":NOTE}
