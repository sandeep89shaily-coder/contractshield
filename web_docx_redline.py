"""Conservative full-document redline: only exact single-run matches."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from web_review import read_document
from web_redline import amendment_plan, tracked_run

def apply_docx(data, result):
    text=read_document("source.docx",data)
    doc=Document(BytesIO(data))
    if doc.tables or any(doc.element.xpath(".//w:ins | .//w:del | .//w:fldSimple | .//w:fldChar | .//w:sdt | .//w:hyperlink | .//w:drawing | .//w:moveFrom | .//w:moveTo")):
        raise ValueError("Complex or previously revised DOCX is unsupported.")
    if any("header" in str(part.partname) or "footer" in str(part.partname) for part in doc.part.package.parts):
        raise ValueError("Header/footer documents require manual redlining.")
    plan,skipped=amendment_plan(text,result)
    applied=[]
    for i,start,end,quote,replacement in plan:
        if any(c in quote+replacement for c in "\r\n\t"):
            skipped.append((i,"Multiline or tabbed amendments require manual review"))
            continue
        matches=[]
        for p in doc.paragraphs:
            for run in p.runs:
                if run.text==quote and all(child.tag in (qn("w:rPr"),qn("w:t")) for child in run._r):
                    matches.append((p,run))
        if len(matches)!=1:
            skipped.append((i,"Not an exact unique whole-run match"))
            continue
        p,run=matches[0]
        rpr=run._r.find(qn("w:rPr"))
        tracked_run(p,quote,False,i*2-1)
        deleted=p._p[-1]
        tracked_run(p,replacement,True,i*2)
        inserted=p._p[-1]
        for node in (deleted,inserted):
            if rpr is not None:
                node[0].insert(0,deepcopy(rpr))
        run._r.addprevious(deleted)
        run._r.addprevious(inserted)
        p._p.remove(run._r)
        applied.append(i)
    if not applied:
        return None,applied,sorted(skipped)
    buf=BytesIO()
    doc.save(buf)
    return buf.getvalue(),applied,sorted(skipped)
