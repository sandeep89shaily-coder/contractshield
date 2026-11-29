"""Local candidate screening, not a determination of contractual conflict."""
import re
from itertools import combinations

# Narrow patterns deliberately avoid inferring equivalence of different events.
PATTERNS={
    "Payment period":r"\b(?:payment is due|invoices? (?:shall|must|will) be paid)\s+(?:within|in)\s+(\d{1,4})\s+(?:(calendar|business|working)\s+)?days\b",
    "Termination notice":r"\b(?:either party|each party)\s+may terminate\s+(?:this agreement\s+)?(?:upon|on|with)\s+(\d{1,4})\s+(?:(calendar|business|working)\s+)?days?\s+(?:of\s+)?(?:written\s+)?notice\b",
    "Aggregate liability cap":r"\baggregate liability\s+(?:shall not exceed|is limited to|shall be capped at)\s+(CAD\s*\$|USD\s*\$|\$)\s*(\d{1,3}(?:,\d{3})+|\d+)(?![\d,]|\.\d)",
    "Confidentiality survival":r"\bconfidentiality obligations\s+(?:shall|will) survive\s+(?:termination\s+)?for\s+(\d{1,4})\s+(years?|months?)\b",
}
NOTE="Potential inconsistency only. Confirm parties, scope, triggering events, exceptions, amendments and order of precedence; different terms may legitimately coexist."

def conflict_candidates(text):
    if not isinstance(text,str) or not 100<=len(text.strip())<=60000:
        raise ValueError("Document outside preview limits.")
    rows=[]
    limited=False
    for topic,pattern in PATTERNS.items():
        matches=list(re.finditer(pattern,text,re.I))
        if len(matches)>30:
            limited=True
        facts=[]
        for m in matches[:30]:
            # Retain surrounding clause context, not just the matched number.
            a=text.rfind("\n",0,m.start())+1
            b=text.find("\n",m.end())
            if b<0:b=len(text)
            # Bounded snippets preserve the complete match.
            a=max(a,m.start()-180)
            b=min(b,m.end()+180)
            g=m.groups()
            if topic=="Aggregate liability cap":
                value=int(g[1].replace(",",""))
                basis=re.sub(r"\s+","",g[0].upper())
            else:
                value=int(g[0])
                basis=(g[1] or "unspecified").lower().rstrip("s")
            facts.append((value,basis,m.start(),m.end(),text[a:b]))
        for x,y in combinations(facts,2):
            if x[0]==y[0] or x[1]!=y[1]:
                continue
            rows.append({"topic":topic,"first_value":x[0],"second_value":y[0],"basis":x[1],
                         "first_evidence":x[4],"second_evidence":y[4],
                         "first_span":[x[2],x[3]],"second_span":[y[2],y[3]],"note":NOTE})
            if len(rows)>=50:
                return {"items":rows,"limited":True,"note":NOTE}
    return {"items":rows,"limited":limited,"note":NOTE}
