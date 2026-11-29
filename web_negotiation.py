"""Consumer adapter around the recovered enterprise negotiation engine."""
from core_schema import ContractAnalysis, Finding, NEG_MUST, NEG_STRONG, NEG_ACCEPT, KIND_MISSING, KIND_RISK
from negotiation import build_position
from clause_benchmarks import get_benchmark

def browser_position(result):
    context = result.get("review_context", {})
    findings = []
    for index, item in enumerate(result["issues"]):
        if item.get("release_status", "") != "draft_for_review":
            continue
        priority = {"essential": NEG_MUST, "recommended": NEG_STRONG, "optional": NEG_ACCEPT}[item["priority"]]
        f = Finding(finding_id=str(index+1), clause_key="web_"+str(index+1),
                    clause_label=item["title"], finding=item["explanation"],
                    kind=KIND_RISK if item["quote"] else KIND_MISSING,
                    risk=item["risk"].upper(), negotiation_priority=priority,
                    recommended_position=item["replacement"], fallback_position=item["fallback"])
        findings.append(f)
    analysis = ContractAnalysis(findings=findings, contract_type=context.get("contract_type",""),
                                province=context.get("province","Ontario"), client_role=context.get("role",""))
    position = build_position(analysis).to_dict()
    # Never imply the AI established statutory compliance or a safe compromise.
    statutory = [f for f in result.get("rule_findings",[]) if f.get("kind","").upper()=="STATUTORY"]
    position["statutory_review"] = [{"issue": f["issue"], "authority": f.get("authority","")} for f in statutory]
    # Overlap between AI recommendations and statutory findings is not reliably
    # mapped yet: suppress all fallback display in this derived negotiation view.
    if statutory:
        for group in ("must_change","strongly_prefer","can_accept"):
            for row in position[group]:
                row["fallback"] = ""
                row["negotiable"] = False
    position["note"] = "Proposed priorities only; not a signing clearance. Verify mandatory legal rights before negotiating."
    return position

def indicative_guideline(category, contract_type):
    aliases = {"Master Services Agreement":"Service Agreement",
               "Independent Contractor Agreement":"Independent Contractor",
               "Employment Agreement":"Employment Contract",
               "Non-Disclosure Agreement":"NDA / Confidentiality"}
    # Do not surface recovered employment non-compete or other legal claims as market norms.
    if category == "non_compete" or contract_type not in ("Master Services Agreement","Independent Contractor Agreement","Supply Agreement","Commercial Lease","SaaS Agreement"):
        return {}
    row = get_benchmark(category, aliases.get(contract_type,contract_type))
    return {"guideline": dict(row), "status":"unverified illustrative negotiation guideline, not market data or law"} if row else {}

def negotiation_email(result):
    """Deterministic correspondence; never disclose private fallback positions."""
    position=browser_position(result)
    lines=["Hello,","","Thank you for sending the agreement. Before proceeding, we would like to discuss the following proposed revisions.",""]
    if position["statutory_review"]:
        return ""  # do not export negotiation wording when statutory overlap is unresolved
    count=0
    for group in ("must_change","strongly_prefer"):
        for row in position[group]:
            count+=1
            lines.extend([str(count)+". "+row["clause"],"Proposed wording: "+row["ask"],""])
    if not count:
        return ""
    lines.extend(["Please let us know whether these changes can be accommodated. All terms remain subject to final review.","","Thank you."])
    return "\n".join(lines)

def commercial_guidelines(contract_type):
    """Selected discussion topics; omit legal assertions and unsourced commentary."""
    rows=[]
    for category in ("payment_terms","liability_cap","termination_notice","confidentiality_term","insurance"):
        item=indicative_guideline(category,contract_type)
        if not item:
            continue
        values={k:v for k,v in item["guideline"].items() if k in ("standard","floor","ceiling")}
        if values:
            rows.append({"topic":category.replace("_"," ").title(),"values":values,
                         "note":"Illustrative inherited heuristic, not surveyed market data, legal limits or a recommendation for this deal."})
    return rows
