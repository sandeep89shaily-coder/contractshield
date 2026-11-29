"""Local text comparison, adapted from enterprise compare_versions."""
from difflib import SequenceMatcher

def compare_versions(original, revised):
    if not all(isinstance(t,str) and 100 <= len(t.strip()) <= 60000 for t in (original,revised)):
        raise ValueError("Both documents must contain 100–60,000 readable characters.")
    a, b = original.splitlines(), revised.splitlines()
    if len(a)+len(b)>12000:
        raise ValueError("Too many lines for preview comparison.")
    out=[]
    for tag,i,j,k,l in SequenceMatcher(None,a,b,autojunk=True).get_opcodes():
        if tag!="equal":
            out.append(dict(kind=tag, original="\n".join(a[i:j]), revised="\n".join(b[k:l])))
    return out
