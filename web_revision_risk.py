"""Compare screening results, not legal resolution or acceptance."""
from collections import Counter
from web_compare import compare_versions
from web_conflicts import conflict_candidates
from web_counteroffer import amendment_status

NOTE="Local screening only. Changed or absent findings do not establish resolution; new findings may reflect wording changes or detector limitations. Confirm all passages and context."

def scan_rows(text,context):
    from core_service import CoreService
    scan=CoreService().scan(text,contract_type=context["contract_type"],province=context["province"],client_role=context["role"])
    return [{"issue":f.finding,"kind":f.kind,"risk":f.risk,"quote":f.primary_quote or ""} for f in scan.sorted_findings()]

def revision_risk(original,revised,result,scanner=scan_rows):
    changes=compare_versions(original,revised)
    context=result.get("review_context",{})
    if context.get("province")!="Ontario" or not context.get("role") or not context.get("contract_type"):
        raise ValueError("Complete an original Ontario contract review first.")
    tracked=amendment_status(original,revised,result)
    for row,item in zip(tracked,result["issues"]):
        quote=item["quote"]
        row["original_evidence"]=quote
        row["revised_evidence"]=""
        if quote and quote in revised:
            row["revised_evidence"]=quote
        elif row["status"]=="proposed_wording_found_review_context" and not item.get("quality_warnings"):
            row["revised_evidence"]=item["replacement"]
        elif row["status"]=="proposed_wording_found_review_context":
            row["status"]="restricted_draft"
    before= scanner(original,context)
    after= scanner(revised,context)
    def key(row):
        return tuple(row.get(k,"") for k in ("kind","issue","risk","quote"))
    def additions(old,new):
        counts=Counter(key(r) for r in old)
        out=[]
        for r in new:
            k=key(r)
            if counts[k]:
                counts[k]-=1
            else:
                out.append(r)
        return out
    new_rules=additions(before,after)
    absent_rules=additions(after,before)
    a,b=conflict_candidates(original),conflict_candidates(revised)
    def conflict_key(r):
        return (r["topic"],r["basis"],tuple(sorted((r["first_evidence"],r["second_evidence"]))))
    previous={conflict_key(r) for r in a["items"]}
    return {"tracked":tracked,"new_or_changed_rules":new_rules,"no_longer_matching_rules":absent_rules,
            "new_or_changed_conflicts":[r for r in b["items"] if conflict_key(r) not in previous],
            "conflict_screen_limited":a["limited"] or b["limited"],"changed_blocks":len(changes),"note":NOTE}
