"""Curated drafting references, not findings of legal breach."""
import re

def drafting_references(issues):
    refs = []
    drafts = "\n".join(i["replacement"] + "\n" + i["fallback"] for i in issues)
    if re.search(r"interest", drafts, re.I) and re.search(r"per month|monthly|per annum", drafts, re.I):
        refs.append({"authority": "Interest Act, s. 4",
                     "url": "https://laws-lois.justice.gc.ca/eng/acts/I-15/section-4.html",
                     "note": "Check equivalent annual rate disclosure for subannual contractual interest; statutory exceptions apply.",
                     "checked": "2026-11-29"})
    if re.search(r"copyright|moral rights", drafts, re.I):
        refs.extend([{"authority": "Copyright Act, s. 13(4)",
                      "url": "https://laws-lois.justice.gc.ca/eng/acts/C-42/section-13.html",
                      "note": "Check signed written assignment or grant by the owner or authorized agent.",
                      "checked": "2026-11-29"},
                     {"authority": "Copyright Act, s. 14.1",
                      "url": "https://laws-lois.justice.gc.ca/eng/acts/C-42/section-14.1.html",
                      "note": "Moral rights may be waived but not assigned; copyright assignment alone does not waive them.",
                      "checked": "2026-11-29"}])
    return refs
