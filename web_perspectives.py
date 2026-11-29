"""Conditional two-party discussion, not a second legal review or proposed legal text."""
import re
from web_consequences import TOPICS

VIEWS={
    "Payment timing":("Predictable payment and enough cash to fund delivery.","Time to verify invoices and manage cash flow.","Agree a defined invoice trigger, dispute process and realistic payment period."),
    "Liability":("Protection from exposure disproportionate to fees and available insurance.","Meaningful remedies for losses caused by the supplier.","Discuss a defined cap, scope, insurance and justified exceptions without assuming a cap is legally effective."),
    "Termination":("Recovery of earned fees and committed costs; predictable notice.","Flexibility to exit and maintain continuity of services.","Discuss notice, accrued fees, transition support and proportionate exit arrangements."),
    "Indemnity":("Clearly bounded claim triggers and control over defence.","Protection against specified third-party claims.","Discuss reciprocal responsibilities where appropriate, defence procedure and applicable limits."),
    "Renewal":("Predictable revenue and sufficient planning time.","Freedom to reassess price and continuing need.","Discuss renewal length, transparent notice and opt-out arrangements."),
    "Price changes":("Ability to recover demonstrable increases in delivery costs.","Budget certainty and advance notice.","Discuss a defined formula, frequency, cap and notice period."),
    "Deposits":("Security for genuine upfront commitments.","Protection against inappropriate retention of prepaid funds.","Discuss stated purpose, refund conditions and accounting for deductions."),
    "Intellectual property":("Retention of pre-existing tools and reusable know-how.","Sufficient rights to use and maintain purchased deliverables.","Distinguish background IP from deliverables and discuss transfer timing and usage rights."),
    "Scope changes":("Payment and time adjustments for additional work.","Control over deliverables, costs and schedule.","Discuss written change approval and agreed price and schedule adjustments."),
}
NOTE="Conditional commercial interests for the two stated roles. Not a separate legal review, a finding that either party has these rights, or approved amendment wording."

def dual_perspectives(result):
    context=result.get("review_context",{})
    role=context.get("role")
    if role not in ("Seller / supplier","Buyer / customer") or context.get("contract_type") not in ("Master Services Agreement","Independent Contractor Agreement","Supply Agreement"):
        return {"items":[],"note":"Two-party discussion currently supports selected commercial agreements with buyer and supplier roles. Other contracts require tailored review."}
    rows=[]
    seen=set()
    for index,item in enumerate(result.get("issues",[]),1):
        quote=item.get("quote","")
        if not quote.strip():
            continue
        for topic,pattern,_,_ in TOPICS:
            if (topic,quote) in seen or not re.search(pattern,quote,re.I|re.S):
                continue
            seen.add((topic,quote))
            seller,buyer,discussion=VIEWS[topic]
            rows.append(dict(index=index,topic=topic,evidence=quote,seller=seller,buyer=buyer,discussion=discussion))
            if len(rows)>=50:
                return {"items":rows,"note":NOTE+" Candidate limit reached; other topics may exist."}
    return {"items":rows,"note":NOTE}
