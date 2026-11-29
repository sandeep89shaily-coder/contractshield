"""Local-only redaction aid; never a guarantee of anonymity."""
import re
from pipeda_compliance import PI_PATTERNS, detect_personal_information

def redact_preview(text):
    if not isinstance(text,str) or not 100<=len(text.strip())<=60000:
        raise ValueError("Invalid preview length")
    spans=[]
    counts={}
    for category, cfg in PI_PATTERNS.items():
        matches=list(re.finditer(cfg["regex"],text,re.IGNORECASE))
        if matches:
            counts[category]=len(matches)
            spans.extend((m.start(),m.end()) for m in matches)
    merged=[]
    for start,end in sorted(spans):
        if merged and start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    redacted=text
    for start,end in reversed(merged):
        redacted=redacted[:start]+"[REDACTED]"+redacted[end:]
    return {"text":redacted,"counts":counts,"remaining_categories":[f.category for f in detect_personal_information(redacted)],
            "note":"Pattern-based redaction may miss names, identifiers and confidential business information, and may remove legitimate contract terms. Manually verify every page. Confidential uploads remain prohibited."}
