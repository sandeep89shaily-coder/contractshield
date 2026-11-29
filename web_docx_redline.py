"""Conservative full-document redline: exact matches within simple uniformly formatted runs."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.text.run import Run
from web_review import read_document
from web_redline import amendment_plan, tracked_run

def apply_docx(data, result, selected=None):
    text=read_document("source.docx",data)
    doc=Document(BytesIO(data))
    if doc.tables or any(doc.element.xpath(".//w:ins | .//w:del | .//w:fldSimple | .//w:fldChar | .//w:sdt | .//w:hyperlink | .//w:drawing | .//w:moveFrom | .//w:moveTo")):
        raise ValueError("Complex or previously revised DOCX is unsupported.")
    if any("header" in str(part.partname) or "footer" in str(part.partname) for part in doc.part.package.parts):
        raise ValueError("Header/footer documents require manual redlining.")
    plan,skipped=amendment_plan(text,result)
    if selected is not None:
        if any(type(i) is not int or not 1<=i<=len(result['issues']) for i in selected):
            raise ValueError('Invalid recommendation selection.')
        chosen=set(selected)
        skipped.extend((row[0],'Not selected') for row in plan if row[0] not in chosen)
        plan=[row for row in plan if row[0] in chosen]
    applied=[]
    for i,start,end,quote,replacement in plan:
        if any(c in quote+replacement for c in "\r\n\t"):
            skipped.append((i,"Multiline or tabbed amendments require manual review"))
            continue
        matches=[]
        for p in doc.paragraphs:
            for run in p.runs:
                if quote in run.text and run.text.count(quote)==1 and all(child.tag in (qn("w:rPr"),qn("w:t")) for child in run._r):
                    matches.append((p,run))
        if len(matches)!=1:
            skipped.append((i,"Not an exact unique supported run match"))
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
        before,after=run.text.split(quote,1)
        if before:
            prefix=deepcopy(run._r)
            Run(prefix,p).text=before
            run._r.addprevious(prefix)
        run._r.addprevious(deleted)
        run._r.addprevious(inserted)
        if after:
            suffix=deepcopy(run._r)
            Run(suffix,p).text=after
            run._r.addprevious(suffix)
        p._p.remove(run._r)
        applied.append(i)
    if not applied:
        return None,applied,sorted(skipped)
    buf=BytesIO()
    doc.save(buf)
    return buf.getvalue(),applied,sorted(skipped)
