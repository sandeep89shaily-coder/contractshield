# ══════════════════════════════════════════════════════════════
# PIPEDA COMPLIANCE MODULE — ContractShield v12.5
#
# Three components addressing the gaps identified in the PIPEDA
# analysis:
#
#   1. PI Detection — scans contract text for personal information
#      patterns before the API call and warns the lawyer.
#   2. Retainer Clause Template — plain-English disclosure for
#      client retainer agreements.
#   3. Retention utilities — enforce matter store expiry.
#
# ══════════════════════════════════════════════════════════════
import re
from dataclasses import dataclass
from typing import List


# ── 1. PERSONAL INFORMATION DETECTION ────────────────────────

@dataclass
class PIFinding:
    category:    str
    pattern_key: str
    matches:     List[str]
    count:       int
    risk:        str   # "HIGH" | "MEDIUM" | "LOW"
    guidance:    str


# Regex patterns keyed by PI category.
# All patterns are case-insensitive and match common Canadian formats.
PI_PATTERNS = {
    "SIN (Social Insurance Number)": {
        # Require SIN-related context words to reduce false positives on invoice/serial numbers.
        # Matches: "SIN: 123 456 789", "social insurance number 123-456-789",
        #          "sin no. 123 456 789", "s.i.n. 123456789"
        # Does NOT match: bare 9-digit numbers, phone numbers, file references.
        "regex":    r'(?:\bSIN\b|social\s+insurance\s+(?:number|no\.?)|\bs\.?i\.?n\.?\s*(?:no\.?|number|#)?)\s*[:\-]?\s*\d{3}[-\s]?\d{3}[-\s]?\d{3}\b',
        "risk":     "HIGH",
        "guidance": (
            "Social Insurance Numbers are among the most sensitive PI under PIPEDA. "
            "Strongly consider redacting before upload. If retained, document the "
            "necessity and ensure the client retainer discloses AI processing."
        ),
    },
    "Date of birth": {
        # The original matched only 12/03/1985 and 12-03-1985. It
        # missed ISO (1985-03-12) and every written month, both of
        # which are ordinary in Canadian documents — so a claim that
        # dates of birth were redacted was false most of the time.
        "regex":    (
            r'\b(?:born|birth\s*date|d\.?o\.?b\.?|date\s+of\s+birth)'
            r'\s*[:\-]?\s*(?:on\s+)?'
            r'(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}'
            r'|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}'
            r'|\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)'
            r'[a-z]*\.?,?\s+\d{4}'
            r'|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?'
            r'\s+\d{1,2},?\s+\d{4})'
        ),
        "risk":     "HIGH",
        "guidance": "Date of birth combined with name constitutes highly sensitive PI.",
    },
    "Canadian postal code": {
        "regex":    r'\b[A-Za-z]\d[A-Za-z]\s?\d[A-Za-z]\d\b',
        "risk":     "MEDIUM",
        "guidance": (
            "Postal codes alone are not PI, but combined with a name or address they "
            "identify an individual's location. Flag for context review."
        ),
    },
    "Phone number": {
        "regex":    (r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b'),
        "risk":     "MEDIUM",
        "guidance": "Phone numbers are PI when linked to an identifiable individual.",
    },
    "Email address": {
        "regex":    r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b',
        "risk":     "MEDIUM",
        "guidance": "Email addresses are PI under PIPEDA when linked to a natural person.",
    },
    "Bank / financial account": {
        # The original needed the word "account" against the digits.
        # A bare card or account number — which is how they actually
        # appear — went through untouched.
        "regex":    (
            r'\b(?:account|acct\.?|transit|institution|iban|swift)\s*'
            r'(?:no\.?|number|#)?\s*[:\-]?\s*[\d\- ]{5,24}'
            r'|\b(?:\d[ \-]?){15,16}\b'          # card number
            r'|\b\d{5}[\- ]\d{3}[\- ]\d{7}\b'     # transit-institution-account
        ),
        "risk":     "HIGH",
        "guidance": "Financial account details are sensitive PI. Redact before upload.",
    },
    "Health / medical information": {
        # The original matched the LABEL only, so redaction removed
        # "diagnosis" and left "diabetes" — the word signalling
        # sensitivity gone and the sensitive fact still there. That
        # is worse than doing nothing, because the output looks
        # redacted.
        #
        # The label AND what follows it are now captured.
        "regex":    (
            r'\b(?:diagnos(?:is|ed)|medical\s+condition|health\s+'
            r'(?:information|condition)|prescri(?:ption|bed)|'
            r'treatment\s+for|suffers?\s+from)'
            r'(?:\s+(?:of|with|as))?\s*[:\-]?\s*'
            r'[A-Za-z][A-Za-z0-9\s\-\']{0,60}?'
            r'(?=[.,;)\n]|$)'
            r'|\b(?:ohip|health\s+card|disability)\b'
        ),
        "risk":     "HIGH",
        "guidance": (
            "Health information is among the most sensitive PI under PIPEDA and PHIPA "
            "(Ontario). Strong recommendation to redact before upload."
        ),
    },
    "Named individual (signature block)": {
        # The original required "signed by" immediately before the
        # name. Real documents name individuals in party lines,
        # witness blocks, printed-name lines and "per:" lines.
        "regex":    (
            r'(?:signed|executed|agreed|witnessed)\s+by[:\s]+'
            # Generic execution language is not a named signatory. Keep the
            # exclusion narrow: generic parties followed by punctuation or an
            # ordinary temporal/process connector, not arbitrary names.
            r'(?!(?:both|the)\s+parties(?=\s*(?:[.,;!?)]|$|\b(?:before|after|in\s+writing|under\s+this\s+agreement)\b)))'
            r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+)'
            r'|(?:^|\n)\s*(?:per|name|print(?:ed)?\s+name|witness|tenant|'
            r'landlord|employee|purchaser|buyer|seller|vendor)\s*[:\-]\s*'
            r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+)'
            r'|\b([A-Z][a-z]+\s+[A-Z]\.\s+[A-Z][a-z]+)\b'
        ),
        "risk":     "LOW",
        "guidance": (
            "Named signatories are PI if they are natural persons. Corporate signing "
            "officers acting in their professional capacity carry lower PIPEDA risk, "
            "but document the processing purpose in the retainer."
        ),
    },
    "Home / residential address": {
        "regex":    (
            r'\b\d{1,6}\s+[A-Za-z][A-Za-z\s]{2,30}'
            r'(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Court|Ct|'
            r'Boulevard|Blvd|Lane|Ln|Place|Pl|Way|Crescent|Cres)\b'
        ),
        "risk":     "MEDIUM",
        "guidance": (
            "Residential addresses are PI. Commercial premises addresses are not. "
            "Review in context before upload."
        ),
    },
    "Salary / compensation (employment)": {
        "regex":    (
            r'\b(?:base\s+salary|annual\s+salary|total\s+compensation|'
            r'hourly\s+rate|wage)\s*(?:of\s*)?(?:\$|CAD)?\s*[\d,]+(?:\.\d{2})?\b'
        ),
        "risk":     "MEDIUM",
        "guidance": (
            "Individual compensation figures in employment contracts are PI. "
            "Consider whether the retainer disclosure covers AI-assisted review."
        ),
    },
}


def detect_personal_information(text: str) -> List[PIFinding]:
    """Scan contract text for personal information patterns.

    Returns a list of PIFinding objects, one per category where matches
    were found. Empty list = no PI patterns detected (but not a guarantee
    — unusual formatting may evade regex).

    Called before the API call so the lawyer can choose to redact or
    confirm consent before proceeding.
    """
    findings = []
    text_check = text[:200_000]  # scan first 200k chars — sufficient for PI detection

    for category, cfg in PI_PATTERNS.items():
        try:
            # finditer, not findall: findall returns a TUPLE for any
            # pattern with more than one group, and those tuples were
            # then used as the text to redact. A name came back as
            # "('', 'John Smith', '')", which matches nothing in the
            # document, so the name was never actually removed.
            matches = [m.group(0) for m in
                       re.finditer(cfg["regex"], text_check, re.IGNORECASE)]
            if matches:
                unique = list(dict.fromkeys(
                    m.strip()[:60] for m in matches if m and m.strip()
                ))[:5]
                findings.append(PIFinding(
                    category    = category,
                    pattern_key = category,
                    matches     = unique,
                    count       = len(matches),
                    risk        = cfg["risk"],
                    guidance    = cfg["guidance"],
                ))
        except re.error:
            pass

    # Sort: HIGH first, then MEDIUM, then LOW
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    findings.sort(key=lambda f: order.get(f.risk, 3))
    return findings


def pi_risk_summary(findings: List[PIFinding]) -> dict:
    """Summarise findings into an overall risk level and action recommendation."""
    if not findings:
        return {
            "level":      "NONE",
            "colour":     "#15803d",
            "summary":    "No personal information patterns detected.",
            "action":     "Standard processing. Document AI use in matter file.",
        }
    high   = [f for f in findings if f.risk == "HIGH"]
    medium = [f for f in findings if f.risk == "MEDIUM"]

    if high:
        return {
            "level":   "HIGH",
            "colour":  "#8B0000",
            "summary": (
                f"{len(high)} high-sensitivity PI category(s) detected "
                f"({', '.join(f.category for f in high[:3])})."
            ),
            "action": (
                "RECOMMENDED: Redact identified PI before upload, OR obtain explicit "
                "client consent covering AI processing and cross-border transfer to "
                "Anthropic's US infrastructure. Add AI disclosure to retainer agreement."
            ),
        }
    if medium:
        return {
            "level":   "MEDIUM",
            "colour":  "#B8860B",
            "summary": (
                f"{len(medium)} medium-sensitivity PI category(s) detected."
            ),
            "action": (
                "Review in context. Ensure client retainer agreement includes AI "
                "processing disclosure. Document the processing purpose."
            ),
        }
    return {
        "level":   "LOW",
        "colour":  "#2563EB",
        "summary": "Low-sensitivity patterns only (named signatories, addresses).",
        "action":  "Standard processing acceptable. Document AI use in matter file.",
    }


# ── 1b. AUTO-REDACTION ───────────────────────────────────────

def redact_personal_information(text: str, findings: List[PIFinding],
                                 placeholder: str = "[REDACTED]") -> tuple:
    """Replace detected PI patterns with redaction placeholders.

    Returns (redacted_text, count) where count is the number of
    substitutions made. The lawyer can download the redacted version
    and use that for the API call instead of the original.

    Only redacts HIGH and MEDIUM risk categories by default. That is a
    real trade rather than an oversight: redacting party names
    degrades the analysis, because the rules reason about who owes
    what to whom.

    But it must not happen SILENTLY while the product claims personal
    information is removed. `redaction_report()` states exactly what
    was left in, and that report is what the disclosure shows.
    """
    redacted = text
    total_count = 0

    for finding in findings:
        if finding.risk not in ("HIGH", "MEDIUM"):
            continue
        cfg = PI_PATTERNS.get(finding.category, {})
        pattern = cfg.get("regex", "")
        if not pattern:
            continue
        label = finding.category.replace(" ", "_").replace("/", "_").upper()
        repl  = f"[REDACTED_{label}]"
        try:
            new_text, n = re.subn(pattern, repl, redacted, flags=re.IGNORECASE)
            redacted = new_text
            total_count += n
        except Exception:
            pass

    return redacted, total_count


# ── 2. RETAINER CLAUSE TEMPLATE ───────────────────────────────

def generate_retainer_disclosure(firm_name: str = "[FIRM NAME]",
                                  jurisdiction: str = "Ontario") -> str:
    """Generate a plain-English retainer disclosure clause.

    Designed for insertion into a standard client retainer agreement.
    Addresses PIPEDA consent, purpose limitation, cross-border transfer,
    and Anthropic's no-training commitment.
    """
    return f"""
USE OF TECHNOLOGY-ASSISTED REVIEW — CLIENT DISCLOSURE

{firm_name} (the "Firm") uses technology-assisted review tools, including
artificial intelligence ("AI") software, to assist with the review, analysis,
and drafting of legal documents as part of its professional services.

1. AI-Assisted Document Review. The Firm may use ContractShield, an
   AI-assisted contract review tool, to conduct first-pass analysis of
   contracts and legal documents you provide to the Firm. This tool uses
   large language model technology provided by Anthropic PBC ("Anthropic"),
   a U.S.-based artificial intelligence company.

2. How Your Information Is Processed. When a document is submitted for
   AI-assisted review: (a) the document text is transmitted to Anthropic's
   application programming interface (API) for processing; (b) the document
   text is processed in computer memory and is not retained by Anthropic
   beyond the duration of the processing request, in accordance with
   Anthropic's commercial API terms; (c) Anthropic does not use documents
   submitted via its commercial API to train its AI models; and (d) only
   anonymized analysis metadata (risk assessments, issue summaries) is
   stored locally on the Firm's systems — verbatim contract text is not
   retained locally.

3. Cross-Border Transfer. Anthropic's API infrastructure is located in the
   United States. By authorizing AI-assisted review, you acknowledge that
   your documents, which may contain personal information, will be
   transmitted to and processed in the United States. This transfer is
   subject to U.S. law, which may differ from Canadian privacy law. The
   Firm remains accountable for the protection of your personal information
   in accordance with the Personal Information Protection and Electronic
   Documents Act (Canada) ("PIPEDA") and, where applicable, {jurisdiction}
   privacy legislation.

4. Personal Information. If the documents you provide contain personal
   information about identifiable individuals (such as names, addresses,
   salary information, or other personal details), the Firm will use that
   information only for the purpose of providing the legal services
   described in this retainer agreement. You represent that you have
   authority to provide such personal information to the Firm for this
   purpose.

5. Consent. By signing this retainer agreement and providing documents to
   the Firm, you consent to the use of AI-assisted review tools as
   described above. You may withdraw this consent at any time by notifying
   the Firm in writing, in which case the Firm will use alternative
   (non-AI-assisted) review methods, which may affect the timing and cost
   of services.

6. Human Review. All AI-assisted analysis is reviewed by a qualified lawyer
   before any advice, recommendation, or work product is provided to you.
   The AI tool is a productivity aid only and does not replace the
   professional judgment of the Firm's lawyers.

7. Further Information. For questions about how the Firm handles personal
   information, please contact the Firm's Privacy Officer at
   [PRIVACY OFFICER EMAIL]. Anthropic's privacy practices are described at
   https://www.anthropic.com/policies/privacy.

This disclosure is provided in accordance with the Firm's obligations under
PIPEDA and the applicable Law Society rules of professional conduct.
""".strip()


# ── 3. MATTER STORE RETENTION UTILITIES ───────────────────────

def purge_expired_matters(retention_days: int) -> int:
    """Delete matters older than retention_days from the matter store.

    Returns the number of matters deleted.
    Called from the UI settings panel when the user configures retention.
    """
    # Import here to avoid circular imports
    from matter_store import _get_conn, init_db
    from datetime import datetime, timedelta
    init_db()
    cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat()
    with _get_conn() as c:
        result = c.execute(
            "DELETE FROM matters WHERE created_at < ?", (cutoff,))
        return result.rowcount


def purge_all_matters() -> int:
    """Delete ALL matters from the matter store. Irreversible."""
    from matter_store import _get_conn, init_db
    init_db()
    with _get_conn() as c:
        result = c.execute("DELETE FROM matters")
        return result.rowcount


def matters_older_than(days: int) -> int:
    """Count how many matters would be deleted by a given retention period."""
    from matter_store import _get_conn, init_db
    from datetime import datetime, timedelta
    init_db()
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    with _get_conn() as c:
        return c.execute(
            "SELECT COUNT(*) FROM matters WHERE created_at < ?", (cutoff,)
        ).fetchone()[0]


# ══════════════════════════════════════════════════════════════
# What was removed, and what was not
#
# The gap between "personal information is redacted" and what
# redaction actually does is the most dangerous kind of claim in
# this product, because the audience is bound by confidentiality
# and may have relied on it in a retainer.
#
# So the product reports rather than reassures.
# ══════════════════════════════════════════════════════════════
def redaction_report(findings: List[PIFinding]) -> dict:
    """Exactly what redaction did and did not remove."""
    removed, kept = [], []
    for f in findings:
        (removed if f.risk in ("HIGH", "MEDIUM") else kept).append(f.category)
    return {
        "removed": sorted(set(removed)),
        "kept": sorted(set(kept)),
        "complete": not kept,
    }


def redaction_disclosure(findings: List[PIFinding]) -> str:
    """The sentence shown before the text is sent."""
    if not findings:
        return ("No personal information was detected. Detection is pattern "
                "based, so unusual formatting can evade it — check the "
                "document yourself if it is sensitive.")

    report = redaction_report(findings)
    parts = []
    if report["removed"]:
        parts.append("Removed before sending: " + ", ".join(report["removed"])
                     + ".")
    if report["kept"]:
        parts.append(
            "NOT removed: " + ", ".join(report["kept"]) + ". These are needed "
            "for the analysis to make sense — rules reason about who owes "
            "what to whom — so they are sent. Redact them yourself first if "
            "that is not acceptable for this matter.")
    parts.append("Detection is pattern based and is not a guarantee.")
    return " ".join(parts)
