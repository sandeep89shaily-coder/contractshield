"""Local bilingual discrepancy screening; no translation or legal clearance."""
from bilingual import check_equivalence

def compare_languages(english,french):
    if not all(isinstance(t,str) and 100<=len(t.strip())<=60000 for t in (english,french)):
        raise ValueError("Both documents must contain 100–60,000 readable characters")
    report=check_equivalence(english,french).to_dict()
    report["note"]="Local numeric, clause-count and length screening only. Clauses are paired by position; verify alignment. No semantic equivalence or Quebec legal assessment."
    return report
