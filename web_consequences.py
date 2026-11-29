"""Conditional commercial scenarios linked to exact contract evidence."""
import re
from deal_failures import ALL, DETECTED, PRACTICE, STATUTE

# Topic recognition is not a finding that the clause has a particular legal effect.
TOPICS=[
    ("Payment timing",r"\b(?:payment|invoices?|payable)\b.{0,100}\b(?:days|due|late|overdue)\b",
     "If payment is delayed, the payee may need to finance wages, materials or other operating costs while the payer retains cash.",
     "Check when the payment clock starts, dispute exceptions and the financing calculator."),
    ("Liability",r"\bliabilit(?:y|ies)\b|\bconsequential damages\b",
     "If a covered claim arises, the responsible party may face costs beyond the fees earned; a cap may limit some claims but exceptions can change exposure.",
     "Check cap scope, exclusions, insurance and the liability cap calculator."),
    ("Termination",r"\bterminat\w*\b|\bcancell?ation\b",
     "If the agreement ends early, one party may lose expected revenue or service continuity and either party may incur transition or committed costs.",
     "Check notice, accrued fees, refunds, exit obligations and the early termination calculator."),
    ("Indemnity",r"\bindemn\w*\b|\bhold harmless\b",
     "If a qualifying claim occurs, the indemnifying party may need to fund defence or compensation; actual exposure depends on scope and applicable limits.",
     "Check claim triggers, defence control, exclusions and applicable caps."),
    ("Renewal",r"\brenew\w*\b|\bauto[- ]?extend\w*\b",
     "If the renewal conditions are met, the parties may remain committed for another term or need to arrange replacement services.",
     "Check notice deadline, renewal duration, price changes and the renewal calculator."),
    ("Price changes",r"\b(?:price|fee|rate)\w*\b.{0,60}\b(?:increase|adjust|escalat)\w*\b",
     "If an increase takes effect, the payer may need additional budget and the supplier may recover additional costs.",
     "Check frequency, notice, formula, cap and the price escalation calculator."),
    ("Deposits",r"\bdeposit\w*\b",
     "If a deposit is retained or not returned on time, the paying party may lose access to cash pending resolution.",
     "Check refund conditions, permitted deductions and applicable law."),
    ("Intellectual property",r"\b(?:intellectual property|copyright|moral rights|licen[cs]e)\b",
     "If ownership or usage rights are narrower than expected, a party may be unable to reuse, maintain or commercialize work without further permission.",
     "Check background IP, deliverables, transfer timing and retained usage rights."),
    ("Scope changes",r"\b(?:scope|deliverables?)\b.{0,100}\b(?:change|modif|additional|revis)\w*\b",
     "If additional work is requested, the supplier may incur unbudgeted costs and the customer may face delays or disputes over deliverables.",
     "Check written change approval, additional fees and schedule adjustments."),
]
NOTE="Conditional topic illustration, not a determination that the clause is harmful, enforceable or triggered. Confirm the full contract and assumptions."

def consequence_scenarios(result):
    rows=[]
    seen=set()
    for i,item in enumerate(result.get("issues",[]),1):
        quote=item.get("quote","")
        if not quote or not quote.strip():
            continue
        for topic,pattern,scenario,action in TOPICS:
            if re.search(pattern,quote,re.I|re.S) and (topic,quote) not in seen:
                seen.add((topic,quote))
                rows.append(dict(issue=item.get("title",""),scenario=scenario,action=action,
                                 source_key="recommendation-"+str(i),evidence=quote,topic=topic,note=NOTE))
    for finding in result.get("rule_findings",[]):
        issue=finding.get("issue","")
        for failure in ALL:
            if failure.detection!=DETECTED or failure.confidence not in (PRACTICE,STATUTE):
                continue
            if not failure.rule or failure.rule!=issue:
                continue
            rows.append(dict(issue=issue,scenario=failure.consequence,
                             action=failure.action,source_key=failure.key,
                             note="Recovered conditional scenario; not independently validated or a quantified loss. Confirm applicability with a qualified reviewer."))
    return rows
