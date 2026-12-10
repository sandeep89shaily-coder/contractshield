"""Web context helpers. No legal or financial forecasts."""
import re
from decimal import Decimal, ROUND_HALF_UP

def select_type(text, chosen=""):
    from core_service import TYPE_SIGNALS, detect_contract_type
    if chosen:
        if chosen not in TYPE_SIGNALS:
            raise ValueError("Unsupported contract type.")
        return chosen, "user_selected"
    # Specific headings only, avoid matching arbitrary body references.
    head = text.strip().splitlines()[0].strip().rstrip(".:").casefold() if text.strip() else ""
    aliases = {"service agreement": "Master Services Agreement",
               "services agreement": "Master Services Agreement",
               "commercial services agreement": "Master Services Agreement",
               "commercial service agreement": "Master Services Agreement",
               "equipment maintenance services agreement": "Master Services Agreement",
               "consulting agreement": "Master Services Agreement"}
    if head in aliases:
        return aliases[head], "heading_alias"
    kind, _, _ = detect_contract_type(text)
    return kind, "automatic" if kind else "unknown"

def financing_scenario(amount, original_days, proposed_days=30, annual_rate_percent=8):
    """Illustrative simple carrying cost; not damages or a prediction."""
    amount = Decimal(str(amount))
    rate = Decimal(str(annual_rate_percent))
    if not amount.is_finite() or not rate.is_finite() or amount <= 0 or not 0 <= rate <= 100 or not 0 <= proposed_days <= original_days <= 3650:
        raise ValueError("Invalid scenario assumptions.")
    delta = original_days - proposed_days
    cost = (amount * rate / 100 * Decimal(delta) / 365).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    return {"amount": str(amount), "original_days": original_days, "proposed_days": proposed_days,
            "annual_rate_percent": str(rate), "days_reduced": delta, "illustrative_cost": str(cost)}

def contract_amount_signals(text):
    # Explicit currency expressions only. Do not equate any amount to contract value.
    return [{"evidence": m.group(0), "amount": m.group(1).replace(",", ""),
             "currency": "CAD" if m.group(0).upper().startswith("CAD") else "unspecified dollar currency"}
            for m in re.finditer(r"(?<!\w)(?:CAD\s*)?\$\s*(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+(?:\.\d{2})?)(?!\d|,\d|\.\d)", text, re.I)]
