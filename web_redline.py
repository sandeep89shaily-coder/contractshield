"""Tracked amendment schedule; deliberately not an in-place contract editor."""
from io import BytesIO
from datetime import datetime, timezone
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def amendment_plan(text, result):
    candidates, skipped = [], []
    statutory = any(f.get("kind","").upper()=="STATUTORY" for f in result.get("rule_findings",[]))
    for i,item in enumerate(result["issues"],1):
        quote, replacement = item["quote"], item["replacement"]
        if statutory or item.get("release_status")!="draft_for_review" or item.get("quality_warnings"):
            skipped.append((i,"Requires additional review"))
        elif not quote.strip() or not replacement.strip() or quote==replacement:
            skipped.append((i,"Addition or no usable replacement"))
        elif text.find(quote)<0 or text.find(quote,text.find(quote)+1)>=0:
            skipped.append((i,"Source match absent or ambiguous"))
        else:
            start=text.index(quote)
            candidates.append((i,start,start+len(quote),quote,replacement))
    accepted=[]
    for row in candidates:
        if any(row[0]!=other[0] and row[1]<other[2] and other[1]<row[2] for other in candidates):
            skipped.append((row[0],"Overlapping proposed amendments"))
        else:
            accepted.append(row)
    return sorted(accepted,key=lambda r:r[1]), sorted(skipped)

def tracked_run(paragraph, text, insertion, revision_id):
    # Adapted from enterprise app.py tracked insertion/deletion functions.
    node=OxmlElement("w:ins" if insertion else "w:del")
    node.set(qn("w:id"),str(revision_id))
    node.set(qn("w:author"),"ContractShield")
    node.set(qn("w:date"),datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    run=OxmlElement("w:r")
    for index,line in enumerate(text.split("\n")):
        if index:
            run.append(OxmlElement("w:br"))
        t=OxmlElement("w:t" if insertion else "w:delText")
        t.set(qn("xml:space"),"preserve")
        t.text=line
        run.append(t)
    node.append(run)
    paragraph._p.append(node)

def make_amendment_schedule(text,result):
    accepted, skipped=amendment_plan(text,result)
    doc=Document()
    doc.add_heading("ContractShield — Proposed amendments",0)
    doc.add_paragraph("Review-only amendment schedule. Not the original contract or an applied redline. Formatting and surrounding provisions are not reproduced. Obtain qualified review before use.")
    for revision,(i,start,end,quote,replacement) in enumerate(accepted,1):
        doc.add_heading("Recommendation "+str(i),2)
        doc.add_paragraph("Source character range: "+str(start)+"–"+str(end)+" (end exclusive)")
        p=doc.add_paragraph()
        tracked_run(p,quote,False,revision*2-1)
        tracked_run(p,replacement,True,revision*2)
    doc.add_heading("Not exported — manual review",2)
    for i,reason in skipped:
        doc.add_paragraph("Recommendation "+str(i)+": "+reason)
    if not accepted:
        doc.add_paragraph("No amendments met the export criteria.")
    buf=BytesIO()
    doc.save(buf)
    return buf.getvalue()
