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

def ontario_references(text, contract_type, province):
    """Topic references only; no conclusion on statutory applicability."""
    if province != "Ontario":
        return []
    refs = []
    kind = (contract_type or "").lower()
    def add(authority, url, note):
        refs.append(dict(authority=authority, url=url, note=note, checked="2026-11-29"))
    esa = "https://www.ontario.ca/laws/statute/00e41"
    rta = "https://www.ontario.ca/laws/statute/06r17"
    if "employment" in kind:
        add("Employment Standards Act, 2000, s. 5", esa, "Review minimum employment standards; confirm coverage and any greater contractual benefit.")
        if re.search(r"non[- ]?compet|not compete", text, re.I):
            add("Employment Standards Act, 2000, s. 67.2", esa, "Review non-compete restrictions, agreement date, executive and sale-of-business exceptions.")
    if "residential" in kind and ("lease" in kind or "tenan" in kind):
        if re.search(r"\bpets?\b|\banimals?\b", text, re.I):
            add("Residential Tenancies Act, 2006, s. 14", rta, "Check no-pet clause restrictions and applicable tenancy coverage or other lawful restrictions.")
        if re.search(r"remaining rent|accelerat", text, re.I):
            add("Residential Tenancies Act, 2006, s. 15", rta, "Review acceleration of remaining rent or sums upon default.")
        if re.search(r"deposit", text, re.I):
            add("Residential Tenancies Act, 2006, ss. 105–106", rta, "Distinguish rent deposits from prohibited security deposits; confirm statutory coverage and deposit rules.")
    return refs
