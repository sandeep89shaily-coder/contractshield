"""Local obligation screening, not an authoritative calendar or legal interpretation."""
import re
from fact_extraction import extract_dates, extract_partial_dates

NOTE="Candidate extracted from original text. Verify responsible party, conditions, trigger, amendments and applicable calendar. No due date is inferred."

# Work with original offsets, never normalized text offsets.
PERIOD=re.compile(r"\b(?:\d{1,4}|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|fifteen|thirty|sixty|ninety)\s*(?:\(\d{1,4}\)\s*)?(?:(?:business|working|calendar|banking)\s+)?(?:hours?|days?|weeks?|months?|years?)\b",re.I)
AMBIGUOUS=re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
DUTY=re.compile(r"\b(?:shall|must|is required to|agrees to|will not|may terminate|may cancel)\b",re.I)
TOPICS=[
    ("Payment",r"\b(?:pay|payment|invoices?|fees|rent)\b"),
    ("Renewal",r"\brenew\w*\b"),
    ("Notice / termination",r"\b(?:notice|terminat\w*|cancel\w*)\b"),
    ("Delivery / performance",r"\b(?:deliver\w*|complet\w*|perform\w*|milestone\w*)\b"),
    ("Confidentiality",r"\bconfidential\w*\b"),
    ("Insurance",r"\binsur\w*\b"),
    ("Deposit / refund",r"\b(?:deposit|refund\w*)\b"),
    ("Reporting",r"\b(?:report\w*|notif\w*)\b"),
]

def extract_obligations(text):
    if not isinstance(text,str) or not 100<=len(text.strip())<=60000:
        raise ValueError("Document outside preview limits.")
    dates={d.span.start:d for d in extract_dates(text)+extract_partial_dates(text)}
    rows=[]
    # Candidate snippets split at line and sentence boundaries. Retain literal text.
    for m in re.finditer(r"[^\n]+",text):
        for seg in re.finditer(r"[^\n]+?(?:[.!?](?=\s|$)|$)",m.group()):
            raw=seg.group()
            evidence=raw.strip()
            if not evidence:
                continue
            start=m.start()+seg.start()+len(raw)-len(raw.lstrip())
            end=start+len(evidence)
            topics=[name for name,pattern in TOPICS if re.search(pattern,evidence,re.I)]
            timing=[]
            for pos,d in sorted(dates.items()):
                if start<=pos and d.span.end<=end:
                    timing.append({"stated":text[pos:d.span.end],"date":d.value.isoformat() if d.value else None,"kind":"explicit_date" if d.value else "incomplete_date"})
            for p in PERIOD.finditer(evidence):
                a=start+p.start()
                b=start+p.end()
                if any(a<d.span.end and b>pos for pos,d in dates.items()):
                    continue
                if re.match(r"\s+of\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\b",evidence[p.end():],re.I) and re.search(r"\bdays?$",p.group(),re.I):
                    continue
                timing.append({"stated":p.group(),"date":None,"kind":"stated_period"})
            for p in AMBIGUOUS.finditer(evidence):
                timing.append({"stated":p.group(),"date":None,"kind":"numeric_date_requires_confirmation"})
            if not timing and not DUTY.search(evidence):
                continue
            # Do not truncate a clause into misleading evidence.
            if len(evidence)>3000:
                continue
            rows.append({"topics":topics or ["Other"],"evidence":evidence,"start":start,"end":end,
                         "timing":timing,"kind":"obligation_candidate" if DUTY.search(evidence) else "timing_candidate","note":NOTE})
            if len(rows)>=200:
                return {"items":rows,"limited":True,"note":NOTE}
    return {"items":rows,"limited":False,"note":NOTE}
