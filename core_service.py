# ══════════════════════════════════════════════════════════════
# CONTRACT INTELLIGENCE CORE — service layer
#
# ContractShield was a Streamlit script with the analysis logic
# living inside the page. That works for one surface and blocks
# every other one: a Word add-in cannot import a Streamlit page.
#
# This module is the seam. It exposes the intelligence as plain
# functions returning ContractAnalysis objects, and optionally
# serves them over loopback HTTP so the Word add-in can call the
# same code the app uses. Nothing here imports streamlit.
#
# Two rules hold everywhere in this file:
#   1. Zero-token work stays local. Clause detection, statutory
#      checks and gap analysis never touch the network.
#   2. The deterministic pass always runs, and always runs FIRST,
#      so its findings exist even if the model call fails.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import logging
import os
import threading

from core_schema import (
    ContractAnalysis, PROV_DETERMINISTIC, RISK_ORDER,
    findings_from_statutory_flags, findings_from_ai,
    findings_from_missing_clauses, merge_findings,
)
import aps_facts
import aps_rules
import data_residency
import doc_structure
import fact_extraction
import pipeda_compliance
import commercial_profiles
import completeness
import consumer_rules
import employment_rules
import precon_profile
import precon_rules
import contract_profiles
import rules_engine

_log = logging.getLogger("contractshield.core")

# Rule packs register themselves with the engine on import. Called
# explicitly so the dependency is visible to a reader and to the
# static analysis gate rather than being an invisible side effect.
aps_rules.register()
precon_profile.register()
precon_rules.register()
employment_rules.register()
consumer_rules.register()
commercial_profiles.register()

DEFAULT_PORT = 8733       # JSON API (http)
PANE_PORT = 8734          # Word task pane assets (https — Office requires it)
LOOPBACK = "127.0.0.1"

# Files served to Word. Office loads the pane over TLS from this
# same loopback host, which is what removes the npm dev-server step
# that made the add-in sideload-only in v9.
PANE_FILES = {
    "/taskpane.html":       ("word_addin/taskpane.html", "text/html; charset=utf-8"),
    "/manifest.xml":        ("word_addin/manifest.xml",  "text/xml; charset=utf-8"),
    "/assets/icon-16.png":  ("word_addin/assets/icon-16.png", "image/png"),
    "/assets/icon-32.png":  ("word_addin/assets/icon-32.png", "image/png"),
    "/assets/icon-64.png":  ("word_addin/assets/icon-64.png", "image/png"),
    "/assets/icon-80.png":  ("word_addin/assets/icon-80.png", "image/png"),
}



# ══════════════════════════════════════════════════════════════
# Contract type detection
#
# Every rule in the engine is gated on contract type: the RTA pack
# only fires on a residential tenancy, and the commercial clause
# checklist only applies to commercial paper. Get the type wrong
# and you get the worst possible output — a lease told it is
# missing an IP ownership clause, and not one word about the
# illegal deposit sitting in clause 3.
#
# The Streamlit app has a dropdown for this. The Word pane has no
# such context: Word just hands over text. So the type has to be
# recovered from the document itself, and it has to be recovered
# before any rule runs.
# ══════════════════════════════════════════════════════════════
TYPE_SIGNALS = {
    "Residential Tenancy Agreement": (
        ("residential tenancy", 6), ("tenancy agreement", 5),
        ("landlord and tenant board", 5), ("standard lease", 4),
        ("rent deposit", 3), ("last month's rent", 3),
        ("the landlord", 2), ("the tenant", 2), ("rental unit", 3),
        ("residential tenancies act", 6), ("monthly rent", 2),
        ("bail résidentiel", 5), ("locateur", 3), ("locataire", 3),
    ),
    "Commercial Lease": (
        ("commercial lease", 6), ("net lease", 4), ("common area", 3),
        ("gross rentable", 3), ("percentage rent", 4), ("the premises", 1),
    ),
    "Employment Agreement": (
        ("employment agreement", 6), ("the employee", 3),
        ("employment standards act", 5), ("termination of employment", 4),
        ("probationary period", 3), ("annual salary", 3),
    ),
    "Independent Contractor Agreement": (
        ("independent contractor", 6), ("not an employee", 4),
        ("contractor shall", 2),
    ),
    "Construction Contract": (
        ("construction act", 5), ("proper invoice", 4), ("the owner", 1),
        ("substantial performance", 4), ("holdback", 5), ("subcontractor", 3),
    ),
    "Home Renovation Contract": (
        ("renovation", 8), ("home improvement", 8), ("the homeowner", 6),
        ("scope of work", 3), ("kitchen", 3), ("basement", 3),
        ("building permit", 4), ("contractor shall", 2), ("remodel", 6),
    ),
    "Consumer Agreement": (
        ("the consumer", 6), ("consumer protection act", 8),
        ("cooling-off", 5), ("direct agreement", 6),
        ("personal, family or household", 6),
    ),
    "Shareholder Agreement": (
        ("shareholder agreement", 10), ("unanimous shareholder", 8),
        ("the shareholders", 4), ("shotgun", 5), ("drag-along", 5),
        ("tag-along", 5), ("right of first refusal", 3),
    ),
    "Partnership Agreement": (
        ("partnership agreement", 10), ("the partners", 4),
        ("partnership interest", 6), ("general partner", 5),
        ("limited partner", 5),
    ),
    "SaaS Agreement": (
        ("software as a service", 9), ("saas", 8), ("subscription term", 5),
        ("uptime", 4), ("service level agreement", 5), ("customer data", 4),
        ("the platform", 3),
    ),
    "Software License Agreement": (
        ("software license agreement", 9), ("licence agreement", 6),
        ("end user licence", 8), ("source code", 4), ("object code", 5),
    ),
    "Distribution Agreement": (
        ("distribution agreement", 10), ("the distributor", 6),
        ("territory", 3), ("resale", 3), ("minimum purchase", 4),
    ),
    "Supply Agreement": (
        ("supply agreement", 9), ("the supplier shall deliver", 5),
        ("purchase order", 4), ("risk of loss", 3), ("incoterms", 5),
    ),
    "Franchise Agreement": (
        ("franchise agreement", 10), ("the franchisee", 8),
        ("the franchisor", 8), ("royalty", 4), ("operations manual", 5),
        ("disclosure document", 4), ("wishart", 8),
    ),
    "Loan Agreement": (
        ("loan agreement", 9), ("the borrower", 6), ("the lender", 6),
        ("principal amount", 5), ("promissory note", 6),
        ("events of default", 4), ("security interest", 3),
    ),
    "Asset Purchase Agreement": (
        ("asset purchase agreement", 10), ("purchased assets", 8),
        ("excluded assets", 7), ("assumed liabilities", 6),
    ),
    "Share Purchase Agreement": (
        ("share purchase agreement", 10), ("the purchased shares", 8),
        ("issued and outstanding shares", 7), ("the vendor's shares", 5),
    ),
    "Non-Disclosure Agreement": (
        ("non-disclosure agreement", 6), ("confidential information", 3),
        ("receiving party", 4), ("disclosing party", 4),
    ),
    "Master Services Agreement": (
        ("master services agreement", 6), ("statement of work", 4),
        ("the services", 1), ("service levels", 3),
    ),
    "Pre-Construction Purchase Agreement": (
        ("tarion", 8), ("tarion addendum", 10),
        ("statement of critical dates", 10), ("new home warrant", 7),
        ("interim occupancy", 8), ("occupancy fee", 7),
        ("firm occupancy date", 8), ("outside occupancy date", 8),
        ("tentative occupancy", 8), ("disclosure statement", 5),
        ("the vendor", 2), ("pre-construction", 8),
        ("new housing rebate", 5), ("development charge", 3),
        ("unregistered", 3), ("proposed declaration", 5),
    ),
    "Purchase Agreement": (
        ("purchase agreement", 5), ("agreement of purchase and sale", 6),
        ("the purchaser", 3), ("the vendor", 3), ("closing date", 3),
    ),
}

# Below this, we do not guess. An unknown type falls back to the
# commercial checklist, which is what the app already did, but the
# caller is told the detection was weak so the UI can ask.
MIN_TYPE_CONFIDENCE = 8


def detect_contract_type(text: str) -> tuple:
    """Return (contract_type, confidence, runner_up).

    Weighted keyword scoring on the first part of the document,
    where titles and recitals live. Deliberately simple and local:
    it runs before any model call and costs nothing.
    """
    if not text:
        return "", 0, ""
    head = text[:6000].lower()
    body = text.lower()
    scores = {}
    for ctype, signals in TYPE_SIGNALS.items():
        score = 0
        for phrase, weight in signals:
            if phrase in head:
                score += weight * 2      # a title match counts double
            elif phrase in body:
                score += weight
        scores[ctype] = score
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, best_score = ranked[0]
    runner_up = ranked[1][0] if len(ranked) > 1 else ""
    if best_score < MIN_TYPE_CONFIDENCE:
        return "", best_score, best
    return best, best_score, runner_up


# ══════════════════════════════════════════════════════════════
# The service
# ══════════════════════════════════════════════════════════════
# Statutory rule key -> the checklist item that names the same
# clause. Kept beside the suppression it serves rather than inside
# a profile, because it is a fact about two layers meeting.
CHECKLIST_ALIASES = {
    "residency": "residency_declaration",
    "hst": "hst",
    "deposit": "deposit_trust",
    "irrevocable": "irrevocable_date",
    "requisition": "requisition_date",
    "conditions": "conditions_waiver",
    "status_certificate": "status_certificate",
    "planning_act": "planning_act",
    "completion": "completion_date",
    "purchase_price": "purchase_price",
}



# ══════════════════════════════════════════════════════════════
# ONE GAP, ONE FINDING
#
# The model is given the deterministic findings and told not to
# contradict them. It was not told not to REPEAT them, so a single
# missing residency clause arrived three times: once from the
# statutory rule, and twice more from the model under two different
# headings, at two different severities.
#
# Three entries for one gap is worse than two, and two is worse than
# one. A reviewer working down a list cannot tell whether the third
# item is a new problem or the first one wearing a hat.
#
# But the model's version is not worthless. The rule says a residency
# representation is missing and cites s.116; the model works out that
# the exposure is 25% of $1,250,000 and names the figure. That is the
# sentence a lawyer repeats to a client.
#
# So they MERGE rather than one winning: the deterministic finding
# keeps its citation and its severity, and takes the model's
# quantified consequence where it has one.
# ══════════════════════════════════════════════════════════════

# What a duplicate looks like. Matching on the finding text would be
# hopeless — the two layers write differently by design — so the
# match is on the SUBJECT: the statute or the clause both are about.
_SAME_SUBJECT = (
    ("s.116", "residency", "non-resident"),
    ("irrevocable",),
    ("requisition", "title search"),
    ("completion date", "closing date"),
    ("deposit holder", "trust account", "in trust"),
    ("status certificate",),
    ("planning act", "consent to sever", "subdivision control"),
    ("rescission", "cooling-off", "10-day", "ten-day"),
    ("waiver", "notice of fulfilment"),
    ("hst", "harmonized sales tax"),
    ("uffi", "ureaformaldehyde"),
)


def _subject_of(finding) -> tuple:
    """Which subject is this finding about, if any."""
    haystack = " ".join(str(x).lower() for x in (
        finding.authority, finding.clause_label, finding.clause_key,
        finding.finding[:220]))
    for group in _SAME_SUBJECT:
        if any(term in haystack for term in group):
            return group
    return ()


def _absorb(kept, duplicate):
    """Fold what the model added into the finding that cites the law.

    Only where the model's version is genuinely more specific. A
    longer sentence is not automatically a better one, but a figure
    the rule could not compute usually is.
    """
    extra = (duplicate.business_consequence or "").strip()
    if extra and len(extra) > len(kept.business_consequence or "") + 40:
        kept.business_consequence = extra
    if not kept.alternative_language and duplicate.alternative_language:
        kept.alternative_language = duplicate.alternative_language
    if duplicate.evidence and not kept.primary_quote:
        kept.evidence.extend(duplicate.evidence)
    kept.corroborated_by_ai = True
    return kept


def dedupe_across_layers(findings) -> list:
    """One finding per subject, keeping the citable one.

    A deterministic finding is kept over an inferred one because it
    can be cited. Where the model found something the rules did not,
    it survives untouched — that is the half of the product the rule
    engine cannot do.
    """
    by_subject = {}
    out = []

    for f in findings:
        subject = _subject_of(f)
        if not subject:
            out.append(f)
            continue

        existing = by_subject.get(subject)
        if existing is None:
            by_subject[subject] = f
            out.append(f)
            continue

        deterministic = PROV_DETERMINISTIC
        if (existing.provenance == deterministic
                and f.provenance != deterministic):
            _absorb(existing, f)                  # keep the citable one
        elif (f.provenance == deterministic
              and existing.provenance != deterministic):
            _absorb(f, existing)
            out[out.index(existing)] = f
            by_subject[subject] = f
        else:
            # Two of the same kind. Keep the more severe.
            # RISK_ORDER counts UP with severity.
            if RISK_ORDER.get(f.risk, 0) > RISK_ORDER.get(existing.risk, 0):
                _absorb(f, existing)
                out[out.index(existing)] = f
                by_subject[subject] = f
            else:
                _absorb(existing, f)

    return out


class CoreService:
    """The contract intelligence core.

    ai_caller: callable(system_prompt, user_prompt, max_tokens) -> str
               Injected so the caller owns provider choice, retries,
               cost tracking and credentials. None = local only, which
               is a supported mode rather than a degraded one: the
               deterministic layer is the part a lawyer relies on.
    """

    def __init__(self, ai_caller=None, policy_store=None):
        self.ai_caller = ai_caller
        self.policy_store = policy_store

    # ── layer 1: zero-token deterministic pass ───────────────
    def scan(self, text: str, contract_type: str = "",
             province: str = "", client_role: str = "",
             blocks=None) -> ContractAnalysis:
        """Local-only analysis. No network, no cost, no model.

        This is the honest floor of the product: everything it
        reports is reproducible and citable.
        """
        # A caller that knows the type passes it. Word does not know,
        # so recover it from the text before any rule runs.
        attempted = False
        detected_type, confidence, runner_up = "", 0, ""
        if not contract_type or contract_type.lower() in ("auto", "auto-detect"):
            attempted = True
            detected_type, confidence, runner_up = detect_contract_type(text)
            contract_type = detected_type

        analysis = ContractAnalysis(
            contract_type=contract_type, province=province,
            client_role=client_role,
        )
        if attempted:
            # Reported whether or not it succeeded. A silent failure
            # here means the commercial checklist runs against a lease
            # and nobody is told why.
            analysis.meta["type_detected"] = bool(detected_type)
            analysis.meta["type_confidence"] = confidence
            analysis.meta["type_runner_up"] = runner_up
            if not detected_type:
                analysis.meta["type_uncertain"] = True

        # ── The fact layer ───────────────────────────────────
        # The document is read ONCE into facts, and rules that have
        # been ported consume those instead of running their own
        # regex over raw text. Every false positive found on the
        # first real filled-in agreement came from text matching, so
        # a ported pack is measurably different, not merely tidier.
        # Word sends its own paragraph and table topology. Where it
        # does, that is authoritative for clause boundaries and every
        # fact gains a pointer the pane can select. Text-only callers
        # fall back to splitting, which is strictly worse and is why
        # the structured path is preferred.
        structure = None
        if blocks:
            structure = doc_structure.from_blocks(blocks)
            if structure.text.strip():
                text = structure.text
        facts = fact_extraction.extract(text, structure=structure)
        analysis_facts = facts

        flags = rules_engine.check_statutory_redlines(
            text, contract_type=contract_type, province=province)

        # APS is ported. Suppress the text-based version of the same
        # rules so a reviewer never sees one finding twice.
        fact_findings = []
        if contract_type in aps_facts.CONTRACT_TYPES:
            fact_findings = aps_facts.run(facts, province=province,
                                          contract_type=contract_type)
            ported = set(aps_facts.AUTHORITY_URLS)
            flags = [f for f in flags if f.get("statute") not in ported]
        redlines = {k: v.get("redline", "")
                    for k, v in getattr(rules_engine, "STATUTORY_REDLINES", {}).items()
                    if isinstance(v, dict)}
        statutory = findings_from_statutory_flags(flags, text, redlines)

        # The checklist only runs where one exists for this document.
        # Falling back to the commercial list is how an Agreement of
        # Purchase and Sale got told it was missing an indemnity
        # clause. Silence beats a list written for something else.
        if contract_profiles.has_checklist(contract_type):
            clauses, labels, _kw = rules_engine.get_profile(contract_type)
            present = rules_engine.detect_clauses_present(text, contract_type)

            # Some clauses are only required when the document says
            # they apply. A status certificate belongs to a
            # condominium sale; demanding one on vacant land is a
            # wrong question, and wrong questions cost more trust
            # than missing ones.
            low_text = text.lower()
            for key, triggers in getattr(
                    contract_profiles, "APS_CONDITIONAL_CLAUSES", {}).items():
                if any(t in low_text for t in triggers):
                    if key not in clauses:
                        clauses = list(clauses) + [key]

            missing = findings_from_missing_clauses(present, clauses, labels)

            # A clause a statutory rule has already reported must not
            # appear again as a missing-protection item. One gap
            # shown twice, at two severities, teaches a reviewer that
            # the list repeats itself.
            #
            # The two layers name the same clause differently — the
            # statutory rule says "residency", the checklist says
            # "residency_declaration" — so the map is explicit.
            # Prefix matching would quietly swallow unrelated
            # clauses that share a stem.
            covered = {f.clause_key for f in statutory}
            covered |= {f.clause_key for f in fact_findings}
            for rule_key, checklist_key in CHECKLIST_ALIASES.items():
                if rule_key in covered:
                    covered.add(checklist_key)
            missing = [f for f in missing if f.clause_key not in covered]
        else:
            present, missing = {}, []
            analysis_note = (
                "No clause checklist exists for this document type, so no "
                "missing-protection findings are reported. The AI review "
                "still covers it in full."
            )

        policy = self._policy_findings(text, contract_type)

        # Blanks are checked before anything else reads the document.
        # Every other rule reasons about what a clause says, so an
        # unfilled term produces silence from all of them and the
        # document reads as clean when it is only incomplete.
        blanks = completeness.check(text, facts=facts)

        analysis.findings = merge_findings(statutory, fact_findings, blanks,
                                           missing, policy)
        analysis.meta["deterministic_only"] = True
        analysis.meta["clauses_present"] = sorted(present.keys())
        analysis.meta["checklist_available"] = contract_profiles.has_checklist(
            contract_type)
        if not analysis.meta["checklist_available"]:
            analysis.meta["checklist_note"] = analysis_note
        analysis.meta["coverage"] = self.coverage(contract_type, province)
        analysis.meta["completeness"] = completeness.summary(text)
        analysis.meta["facts"] = analysis_facts.counts()
        analysis.meta["facts_used"] = bool(fact_findings)
        analysis.meta["structure"] = (structure.counts() if structure
                                      else {"source": "text"})
        return analysis

    # ── layer 2: full pass (deterministic + model) ───────────
    # ══════════════════════════════════════════════════════════
    # PERSONAL INFORMATION
    #
    # Redaction lived only in the Streamlit app. The Word pane and
    # the right-click path called this service directly and sent
    # documents unredacted — while the product claimed personal
    # information was removed before analysis.
    #
    # A privacy control that exists on one surface is not a privacy
    # control. It belongs at the point the text leaves the machine,
    # which is here.
    # ══════════════════════════════════════════════════════════
    redact_before_ai = True

    def prepare_for_ai(self, text: str) -> tuple:
        """Redact before the text goes anywhere. Returns (text, report).

        The report says what was removed AND what was not, because
        the gap between "personal information is redacted" and what
        redaction actually does is the most dangerous claim in this
        product — the audience is bound by confidentiality and may
        have relied on it in a retainer.
        """
        try:
            findings = pipeda_compliance.detect_personal_information(text)
        except Exception as e:
            _log.warning("PI detection failed: %s", e)
            return text, {"ok": False, "disclosure": (
                "Personal information could not be scanned for. Treat this "
                "text as unredacted."), "removed": [], "kept": []}

        report = pipeda_compliance.redaction_report(findings)
        report["disclosure"] = pipeda_compliance.redaction_disclosure(findings)
        report["ok"] = True
        report["detected"] = len(findings)

        if not self.redact_before_ai or not findings:
            report["applied"] = False
            return text, report

        try:
            redacted, count = pipeda_compliance.redact_personal_information(
                text, findings)
        except Exception as e:
            _log.warning("Redaction failed: %s", e)
            report["applied"] = False
            return text, report

        report["applied"] = True
        report["substitutions"] = count
        return redacted, report

    def residency(self, model_id: str = "", region: str = "") -> dict:
        """Where a call on the configured model would be processed."""
        return data_residency.badge(
            model_id or getattr(self, "model_id", ""),
            region or getattr(self, "aws_region",
                              data_residency.CANADA_REGION))

    def analyze(self, text: str, contract_type: str = "", province: str = "",
                client_role: str = "", ai_json: dict = None,
                language: str = "en") -> ContractAnalysis:
        """Full analysis.

        ai_json may be supplied by the caller (the Streamlit app
        already has its own prompt, retry and cost machinery, so it
        passes the parsed result straight in). If it is None and an
        ai_caller was injected, we make the call ourselves.
        """
        analysis = self.scan(text, contract_type, province, client_role)
        analysis.language = language
        analysis.meta["deterministic_only"] = False

        if ai_json is None and self.ai_caller is not None:
            ai_json = self._call_model(text, contract_type, province,
                                       client_role, analysis)

        if isinstance(ai_json, dict) and ai_json:
            inferred = findings_from_ai(ai_json, text)
            analysis.findings = dedupe_across_layers(
                merge_findings(analysis.findings, inferred))
            # What was removed before sending, and what was not.
            analysis.meta["privacy"] = getattr(self, "last_pi_report", {})
            analysis.raw_ai = ai_json
            analysis.executive_summary = str(ai_json.get("executive_summary", ""))
            analysis.verdict = str(ai_json.get("verdict", ""))
        else:
            analysis.meta["ai_unavailable"] = True

        return analysis

    # ── firm policy deviations ───────────────────────────────
    def _policy_findings(self, text: str, contract_type: str) -> list:
        if not self.policy_store:
            return []
        try:
            return self.policy_store.evaluate(text, contract_type)
        except Exception as e:      # policy must never break analysis
            _log.warning("Policy evaluation failed: %s", e)
            return []

    # ── model call (only used when no caller supplies ai_json) ──
    def _call_model(self, text, contract_type, province, client_role,
                    partial: ContractAnalysis) -> dict:
        ground_truth = "\n".join(
            f"- {f.authority or f.clause_label}: {f.finding}"
            for f in partial.deterministic()
        )
        system = (
            "You are a Canadian contract lawyer. Return ONLY valid JSON with "
            "keys: executive_summary, verdict, mandatory_clause_review "
            "(list of {clause, clause_key, status, risk, issue, analysis, "
            "consequence, recommendation, suggested_language, quote, "
            "confidence}), high_exposure_issues (list of {title, clause_key, "
            "severity, issue, analysis, exposure, recommendation, "
            "suggested_language, quote}). No prose outside the JSON."
        )
        # Redact BEFORE the text is put in the prompt. This is the
        # point it leaves the machine, and it is the only place that
        # covers every surface — the Word pane and the right-click
        # path never went through the app's own redaction.
        safe_text, pi_report = self.prepare_for_ai(text)
        self.last_pi_report = pi_report

        user = (
            f"Contract type: {contract_type or 'unspecified'}\n"
            f"Jurisdiction: {province or 'unspecified'}\n"
            f"Client role: {client_role or 'unspecified'}\n"
            # The instruction not to repeat these has been in the
            # prompt from the beginning, and the model repeats them
            # anyway — one missing residency clause came back under
            # two further headings. Prompting is asked here; the
            # guarantee is dedupe_across_layers() on the way out.
            + (f"\nVERIFIED STATUTORY FINDINGS (already established by a "
               f"deterministic rule engine — do not contradict these, do not "
               f"repeat them as your own findings):\n{ground_truth}\n"
               if ground_truth else "")
            + f"\nCONTRACT TEXT:\n{safe_text[:120000]}"
        )
        try:
            raw = self.ai_caller(system, user, 16000)
            return _loads_lenient(raw)
        except Exception as e:
            _log.error("Model call failed: %s", e)
            return {}

    # ── single clause operations (what Word calls) ───────────
    def explain_clause(self, clause_text: str, contract_type: str = "",
                       province: str = "", language: str = "en") -> str:
        det = self.scan(clause_text, contract_type, province)
        if not self.ai_caller:
            if det.findings:
                return "\n".join(f"[{f.authority or 'Checklist'}] {f.finding}"
                                 for f in det.sorted_findings())
            return ("No statutory contravention detected in this clause. "
                    "Connect a model for interpretive analysis.")
        ground = "\n".join(f"- {f.authority}: {f.finding}"
                           for f in det.deterministic())
        system = ("You are a Canadian contract lawyer. Explain the clause in "
                  "plain language: what it does, who it favours, and what it "
                  "costs the client in practice. Six sentences maximum."
                  + (" Respond in French." if language == "fr" else ""))
        user = ((f"Verified statutory findings:\n{ground}\n\n" if ground else "")
                + f"Jurisdiction: {province}\n\nCLAUSE:\n{clause_text}")
        return self.ai_caller(system, user, 1200)

    def rewrite_clause(self, clause_text: str, instruction: str = "",
                       contract_type: str = "", province: str = "",
                       client_role: str = "", language: str = "en") -> str:
        det = self.scan(clause_text, contract_type, province)
        statutory_fix = next((f.alternative_language for f in det.statutory()
                              if f.alternative_language), "")
        if not self.ai_caller:
            return statutory_fix or clause_text
        system = ("You are a Canadian contract drafter. Return ONLY the "
                  "replacement clause text, no commentary, no markdown, no "
                  "quotation marks around it."
                  + (" Draft in French." if language == "fr" else ""))
        user = (
            f"Jurisdiction: {province}. Client acts as: {client_role}.\n"
            + (f"Required statutory position: {statutory_fix}\n"
               if statutory_fix else "")
            + (f"Instruction: {instruction}\n" if instruction else "")
            + f"\nORIGINAL CLAUSE:\n{clause_text}"
        )
        return self.ai_caller(system, user, 2000).strip()

    # ── French ───────────────────────────────────────────────
    def translate_clause(self, clause_text: str, target: str = "fr",
                         contract_type: str = "", province: str = "") -> dict:
        """Translate one clause, for insertion beside the original.

        Deliberately clause-level rather than document-level: a
        lawyer wants the French of the term being negotiated, as a
        tracked change next to the English, not a translated copy of
        the whole agreement.

        The Quebec boundary still holds. Translating a clause is a
        language capability; it does not make the analysis
        Quebec-competent, and the disclosure travels with the result
        so the pane cannot show one without the other.
        """
        import bilingual

        if not self.ai_caller:
            return {"ok": False,
                    "reason": "Translation needs a configured AI provider.",
                    "disclosure": bilingual.disclosure(target)}

        system = (
            "You are a Canadian legal translator. Translate the clause into "
            + ("Canadian legal French, not European French."
               if target == "fr" else "English.")
            + " Keep statute names, section numbers, defined terms and "
              "monetary amounts in their original form. Return ONLY the "
              "translated clause, no commentary and no quotation marks "
              "around it."
        )
        user = (f"Contract type: {contract_type or 'unspecified'}\n"
                f"Jurisdiction: {province or 'unspecified'}\n\n"
                f"CLAUSE:\n{clause_text}")
        try:
            text = (self.ai_caller(system, user, 3000) or "").strip()
        except Exception as e:
            return {"ok": False, "reason": str(e),
                    "disclosure": bilingual.disclosure(target)}

        return {"ok": True, "text": text, "language": target,
                "disclosure": bilingual.disclosure(target)}

    # ── Compare ──────────────────────────────────────────────
    def compare_clause(self, clause_text: str, contract_type: str = "",
                       province: str = "", client_role: str = "") -> dict:
        """Compare a clause against the firm's position and precedent.

        Answers the question a reviewer actually has in front of a
        clause: is this what we usually accept, and if not, what do
        we normally say instead?

        The deterministic half runs first and needs no model: the
        firm's own policy is a stored position, and a statutory
        contravention is a fact. The model is only asked to explain
        the difference.
        """
        facts_analysis = self.scan(clause_text, contract_type=contract_type,
                                   province=province, client_role=client_role)

        policy_positions = []
        if self.policy_store:
            try:
                for item in self.policy_store.items():
                    if item.clause_key in {f.clause_key
                                           for f in facts_analysis.findings}:
                        policy_positions.append({
                            "clause": item.label or item.clause_key,
                            "preferred": item.preferred,
                            "maximum": item.maximum,
                        })
            except Exception:
                pass

        precedent = ""
        try:
            import precedent_clauses
            precedent = precedent_clauses.format_precedents_for_prompt(
                contract_type, {}) or ""
        except Exception:
            precedent = ""

        out = {
            "ok": True,
            "statutory": [f.to_dict() for f in facts_analysis.statutory()],
            "policy": policy_positions,
            "has_precedent": bool(precedent),
            "explanation": "",
        }

        if not self.ai_caller:
            out["explanation"] = (
                "Compared locally against your firm's positions and the "
                "statutory rules. Connect a model for a written comparison "
                "against precedent language.")
            return out

        system = (
            "You are a Canadian contract lawyer comparing one clause against "
            "a firm's standard position and vetted precedent. Be concise. "
            "State: how this clause differs from the standard position, "
            "whether the difference matters, and what to ask for. Do not "
            "contradict the verified statutory findings supplied. Eight "
            "sentences maximum."
        )
        user = (
            f"Jurisdiction: {province}. Client acts as: {client_role}.\n"
            + ("VERIFIED STATUTORY FINDINGS:\n"
               + "\n".join(f"- {f.authority}: {f.finding}"
                           for f in facts_analysis.statutory()) + "\n\n"
               if facts_analysis.statutory() else "")
            + ("FIRM STANDARD POSITIONS:\n"
               + "\n".join(f"- {p['clause']}: preferred {p['preferred']}, "
                           f"maximum {p['maximum']}" for p in policy_positions)
               + "\n\n" if policy_positions else "")
            + (f"PRECEDENT LANGUAGE:\n{precedent}\n\n" if precedent else "")
            + f"CLAUSE UNDER REVIEW:\n{clause_text}"
        )
        try:
            out["explanation"] = (self.ai_caller(system, user, 2000) or "").strip()
        except Exception as e:
            out["ok"] = False
            out["explanation"] = f"Comparison failed: {e}"
        return out

    # ── serialisation for the HTTP surface ───────────────────
    # ══════════════════════════════════════════════════════════
    # Is there enough document here to be worth reviewing?
    #
    # A PDF opened in Word can arrive with almost nothing in it:
    # the page is an image, or the converter left the text in
    # shapes the API cannot reach. Word reports three pages and
    # twelve words.
    #
    # The model answers honestly when that happens — no
    # consideration clause, no subject matter, no execution block,
    # fundamentally incomplete — and every one of those findings is
    # a correct description of twelve words. But the user paid for
    # them, and the findings look like a broken product rather than
    # an empty input.
    #
    # So this runs BEFORE the paid call, and it points at the path
    # that works: the original PDF, read here with OCR.
    # ══════════════════════════════════════════════════════════
    MIN_WORDS_TO_REVIEW = 120
    MIN_WORDS_PER_PAGE = 40

    def readability(self, text: str, page_count: int = 0,
                    whole_document: bool = True) -> dict:
        """Is this enough text to review, and if not, why not.

        The floor applies to a DOCUMENT. A selection is not a
        document: reviewing one clause is a legitimate thing to ask
        for, and a word count that would be alarming for a contract
        is normal for a paragraph.
        """
        words = len((text or "").split())
        if not whole_document:
            return {"words": words, "pages": page_count, "ok": bool(words),
                    "reason": "" if words else "Nothing was selected.",
                    "advice": ""}
        out = {"words": words, "pages": page_count, "ok": True,
               "reason": "", "advice": ""}

        if words >= self.MIN_WORDS_TO_REVIEW and (
                not page_count or words / page_count >= self.MIN_WORDS_PER_PAGE):
            return out

        out["ok"] = False
        if words == 0:
            out["reason"] = "No text could be read from this document."
        elif page_count and words / max(1, page_count) < self.MIN_WORDS_PER_PAGE:
            out["reason"] = (
                f"Only {words} words were read from {page_count} pages. "
                f"A contract of that length carries far more.")
        else:
            out["reason"] = (
                f"Only {words} words were read from this document.")

        out["advice"] = (
            "This is what a scanned or image-only PDF looks like once Word "
            "has opened it: the page is a picture, or the converter left the "
            "text in shapes an add-in cannot reach. Reviewing it would cost "
            "you a paid call and tell you only that the document is empty. "
            "Close it and right-click the original PDF instead, choosing "
            "Review with ContractShield — it is read here with OCR, on this "
            "machine.")
        return out

    def analyze_json(self, payload: dict) -> dict:
        """Full review: deterministic layer plus AI interpretation.

        This is what makes the product general-purpose. The rule
        engine only covers the contract types someone has written a
        pack for; the AI covers everything else. A surface that runs
        only the deterministic layer looks empty on a purchase
        agreement, which reads as "the tool found nothing wrong"
        rather than "the tool has no rules for this yet".
        """
        text = payload.get("text", "")

        # Refuse to spend money on a document that is not there.
        blocks = payload.get("blocks") or []
        pages = int(payload.get("page_count") or 0)
        readable = self.readability(text, pages)
        if not readable["ok"]:
            local = self.scan(text,
                              contract_type=payload.get("contract_type", ""),
                              province=payload.get("province", ""),
                              client_role=payload.get("client_role", ""),
                              blocks=blocks)
            out = local.to_dict()
            out["ai_available"] = self.ai_caller is not None
            out["ai_skipped"] = True
            out["readability"] = readable
            return out

        result = self.analyze(
            text,
            contract_type=payload.get("contract_type", ""),
            province=payload.get("province", ""),
            client_role=payload.get("client_role", ""),
            ai_json=payload.get("ai_json"),
            language=payload.get("language", "en"),
        )
        out = result.to_dict()
        out["ai_available"] = self.ai_caller is not None
        return out

    def coverage(self, contract_type: str, province: str = "") -> dict:
        """What the deterministic engine can and cannot check here.

        Stated plainly so a reviewer knows whether an empty statutory
        list means "this contract is clean" or "nobody has written
        those rules yet". Those are completely different facts and
        conflating them is how a tool loses a lawyer's trust.
        """
        packs = []
        for statute, rule in getattr(rules_engine, "STATUTORY_REDLINES", {}).items():
            if not isinstance(rule, dict):
                continue
            types = rule.get("contract_types")
            provs = rule.get("provinces")
            if types and contract_type not in types:
                continue
            if provs and province and province not in provs:
                continue
            packs.append(statute)

        known_profile = contract_type in getattr(
            rules_engine, "CONTRACT_TYPE_PROFILES", {})
        # Rules that apply to any contract (the interest cap) are not
        # a "pack" for this document type. Reporting them as one would
        # let an NDA look covered when nothing specific to NDAs is
        # checked at all.
        universal = [p for p in packs
                     if not isinstance(
                         rules_engine.STATUTORY_REDLINES.get(p, {}), dict)
                     or not rules_engine.STATUTORY_REDLINES[p].get(
                         "contract_types")]
        specific = [p for p in packs if p not in universal]

        return {
            "contract_type": contract_type,
            "province": province,
            "statutory_rules_available": len(packs),
            "type_specific_rules": len(specific),
            "has_dedicated_pack": bool(specific),
            "statutes": sorted(set(packs)),
            "clause_checklist": ("type-specific" if known_profile
                                 else "general commercial"),
            "checklist_is_generic": not known_profile,
        }

    def scan_json(self, payload: dict) -> dict:
        return self.scan(
            payload.get("text", ""),
            contract_type=payload.get("contract_type", ""),
            province=payload.get("province", ""),
            client_role=payload.get("client_role", ""),
            blocks=payload.get("blocks"),
        ).to_dict()


def _loads_lenient(raw: str) -> dict:
    """Parse JSON that may be wrapped in fences or prose."""
    if isinstance(raw, dict):
        return raw
    s = (raw or "").strip()
    if s.startswith("```"):
        s = s.split("```")[1] if "```" in s[3:] else s[3:]
        if s.lstrip().lower().startswith("json"):
            s = s.lstrip()[4:]
    first, last = s.find("{"), s.rfind("}")
    if first >= 0 and last > first:
        s = s[first:last + 1]
    try:
        return json.loads(s)
    except Exception:
        return {}


# ══════════════════════════════════════════════════════════════
# Loopback HTTP surface — what the Word add-in talks to
#
# Deliberately stdlib only: it has to survive PyInstaller freezing
# and add no wheels to the installer. Bound to 127.0.0.1 so it is
# not reachable from the network, which matters because contract
# text crosses it.
# ══════════════════════════════════════════════════════════════
def build_handler(service: CoreService, token: str = "",
                  asset_root: str = ""):
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        server_version = "ContractShieldCore/1.0"

        def _send(self, code, obj):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers",
                             "Content-Type, X-CS-Token")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self._send(200, {"ok": True})

        def do_GET(self):
            route = self.path.split("?")[0].rstrip("/") or "/"
            if route in ("/health", "/"):
                self._send(200, {"ok": True, "service": "contractshield-core",
                                 "pane": bool(asset_root)})
                return
            # Word task pane assets. Served only when an asset root was
            # supplied, so the JSON API on its own never turns into a
            # file server.
            entry = PANE_FILES.get(self.path.split("?")[0])
            if entry and asset_root:
                rel, ctype = entry
                path = os.path.normpath(os.path.join(asset_root, rel))
                # Path is built from a fixed allow-list, never from the
                # request, but re-check containment anyway.
                if not path.startswith(os.path.normpath(asset_root)):
                    self._send(403, {"error": "forbidden"})
                    return
                try:
                    with open(path, "rb") as fh:
                        body = fh.read()
                except OSError:
                    self._send(404, {"error": "asset not found"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if token and self.headers.get("X-CS-Token") != token:
                self._send(401, {"error": "bad token"})
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(n) or b"{}")
            except Exception as e:
                self._send(400, {"error": f"bad payload: {e}"})
                return

            route = self.path.rstrip("/")
            try:
                if route == "/scan":
                    self._send(200, service.scan_json(payload))
                elif route == "/analyze":
                    self._send(200, service.analyze_json(payload))
                elif route == "/translate":
                    self._send(200, service.translate_clause(
                        payload.get("text", ""),
                        payload.get("target", "fr"),
                        payload.get("contract_type", ""),
                        payload.get("province", "")))
                elif route == "/compare":
                    self._send(200, service.compare_clause(
                        payload.get("text", ""),
                        payload.get("contract_type", ""),
                        payload.get("province", ""),
                        payload.get("client_role", "")))
                elif route == "/coverage":
                    self._send(200, service.coverage(
                        payload.get("contract_type", ""),
                        payload.get("province", "")))
                elif route == "/explain":
                    self._send(200, {"text": service.explain_clause(
                        payload.get("text", ""),
                        payload.get("contract_type", ""),
                        payload.get("province", ""),
                        payload.get("language", "en"))})
                elif route == "/rewrite":
                    self._send(200, {"text": service.rewrite_clause(
                        payload.get("text", ""),
                        payload.get("instruction", ""),
                        payload.get("contract_type", ""),
                        payload.get("province", ""),
                        payload.get("client_role", ""),
                        payload.get("language", "en"))})
                else:
                    self._send(404, {"error": "unknown route"})
            except Exception as e:
                _log.exception("Service error")
                self._send(500, {"error": str(e)})

        def log_message(self, fmt, *args):
            # Never log request bodies: they contain client contract text.
            _log.debug("core-http %s", fmt % args)

    return Handler



def _make_server(port: int, handler):
    """Bind a loopback server that refuses to share its port.

    Windows and POSIX disagree here, and the disagreement matters.
    On POSIX a second bind to a live port fails. On Windows the
    default socket options let a second process bind the SAME port,
    and the two then split incoming connections unpredictably. In
    practice that means a second copy of ContractShield silently
    stealing half of Word's requests, which would look like the
    add-in randomly returning nothing.

    SO_EXCLUSIVEADDRUSE makes Windows behave like POSIX: the second
    instance fails cleanly at startup, serve_all reports it, and the
    Word tab tells the user a second copy is already running.
    """
    import socket
    from http.server import HTTPServer

    class _Server(HTTPServer):
        def server_bind(self):
            if os.name == "nt":
                # Must be set before bind, and is mutually exclusive
                # with SO_REUSEADDR, so clear that first.
                self.allow_reuse_address = 0
                try:
                    self.socket.setsockopt(
                        socket.SOL_SOCKET,
                        getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
                except OSError:
                    pass
            HTTPServer.server_bind(self)

    return _Server((LOOPBACK, port), handler)


def serve(service: CoreService, port: int = DEFAULT_PORT, token: str = "",
          background: bool = True, asset_root: str = "", use_tls: bool = False,
          cert_path: str = "", key_path: str = ""):
    """Start a loopback service. Returns the HTTPServer.

    Two are started in practice: the JSON API on 8733 over plain
    HTTP, and the task pane host on 8734 over TLS, because Office
    will not load a pane from an untrusted scheme.
    """
    httpd = _make_server(port, build_handler(service, token, asset_root))
    if use_tls:
        import local_tls
        if not (cert_path and key_path):
            cert_path, key_path = local_tls.ensure_certificate()
        local_tls.wrap_socket(httpd, cert_path, key_path)
    if background:
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
    else:
        httpd.serve_forever()
    return httpd


def serve_all(service: CoreService, asset_root: str = "",
              api_port: int = DEFAULT_PORT, pane_port: int = PANE_PORT):
    """Start both listeners and report what actually came up.

    Returns {"api": url|None, "pane": url|None, "errors": [...]}.
    Neither failure is fatal: the desktop app is fully usable with
    no Word integration at all, so a port conflict degrades the
    feature rather than the product.
    """
    out = {"api": None, "pane": None, "errors": []}
    try:
        serve(service, port=api_port, background=True, asset_root=asset_root)
        out["api"] = f"http://{LOOPBACK}:{api_port}"
    except OSError as e:
        out["errors"].append(f"API port {api_port}: {e}")

    if asset_root and os.path.isdir(asset_root):
        try:
            serve(service, port=pane_port, background=True,
                  asset_root=asset_root, use_tls=True)
            out["pane"] = f"https://{LOOPBACK}:{pane_port}"
        except Exception as e:
            out["errors"].append(f"Pane host on port {pane_port}: {e}")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    root = os.path.dirname(os.path.abspath(__file__))
    status = serve_all(CoreService(), asset_root=root)
    print(f"ContractShield core service: {status}")
    import time as _t
    while True:
        _t.sleep(3600)
