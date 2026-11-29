"""Conservative counterpart to enterprise negotiation.analyse_counteroffer."""
from web_compare import compare_versions

def amendment_status(original, revised, result):
    compare_versions(original, revised)  # enforce preview bounds
    rows=[]
    for i,item in enumerate(result["issues"],1):
        quote=item["quote"]
        proposal=item["replacement"]
        status="manual_review"
        if item.get("release_status")!="draft_for_review":
            status="restricted_draft"
        elif not quote.strip() or original.find(quote)<0 or original.find(quote,original.find(quote)+1)>=0:
            status="source_not_unique_or_missing"
        elif quote==proposal or not proposal.strip():
            status="no_distinct_proposal"
        elif quote in revised:
            status="original_wording_still_present"
        elif proposal in revised and revised.find(proposal,revised.find(proposal)+1)<0 and proposal not in original:
            status="proposed_wording_found_review_context"
        else:
            status="original_changed_resolution_unconfirmed"
        rows.append(dict(index=i,title=item["title"],status=status))
    return rows
