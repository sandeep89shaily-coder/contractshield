"""Browser adapter for recovered deal context; no legal or market certification."""
import math
from deal_context import DealContext, INDUSTRY_RISK_TIERS, compute_dynamic_thresholds

def deal_snapshot(value, annual_fees, industry, role):
    if industry not in INDUSTRY_RISK_TIERS or role not in ("Seller / supplier","Buyer / customer"):
        raise ValueError("Choose a supported commercial role and industry.")
    for amount in (value, annual_fees):
        if amount is not None and (not math.isfinite(amount) or amount < 0 or amount > 1e12):
            raise ValueError("Invalid deal amount.")
    ctx = DealContext(contract_value_cad=value or None, annual_fees_cad=annual_fees or None,
                      industry=industry, client_is_vendor=role=="Seller / supplier")
    # Only expose selected commercial discussion inputs, never inherited legal claims.
    payment = compute_dynamic_thresholds(ctx,"payment_terms")
    return {"value_cad":ctx.contract_value_cad,"annual_fees_cad":ctx.annual_fees_cad,
            "industry":industry,"size_tier":ctx.deal_size_tier,
            "payment_discussion_days":payment.get("standard_days"),
            "note":"User-entered amounts. Payment guideline is an unvalidated heuristic, not a legal requirement or measured market norm. It does not alter the review score."}
