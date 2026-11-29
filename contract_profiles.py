# ══════════════════════════════════════════════════════════════
# CONTRACT TYPE PROFILES
#
# The engine shipped with exactly two checklists: residential
# tenancy, and a general commercial set that everything else fell
# back to. That fallback is why an Ontario Agreement of Purchase
# and Sale was told it was missing an indemnity clause and a
# limitation of liability clause. Neither belongs in an APS. A tool
# that demands the wrong clauses teaches the reviewer to ignore it,
# which is worse than a tool that says nothing.
#
# This module adds a checklist per contract type and registers them
# with the rule engine. Two design rules:
#
#   1. A checklist lists what SHOULD be in that document, not what
#      is common in contracts generally.
#   2. An unrecognised document type gets NO missing-clause
#      findings. Silence is honest; a wrong list is not.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import rules_engine


# ══════════════════════════════════════════════════════════════
# Ontario Agreement of Purchase and Sale (residential resale)
#
# Built around what actually goes wrong on these deals rather than
# around the statute's table of contents: deposits and the trust
# obligation, the dates that make an offer coherent, and conditions
# that have no way to be satisfied or waived.
# ══════════════════════════════════════════════════════════════
APS_CLAUSES = [
    "purchase_price", "deposit", "irrevocable", "completion_date",
    "requisition_date", "conditions", "title", "chattels_fixtures",
    "hst", "adjustments", "inspection",
    "uffi_warranty", "notices", "survey_title_documents",
    "residency_declaration",
]

# Only demanded where the document says it is a condominium. A
# status certificate has no place in the sale of vacant land, and
# asking for one on a road allowance is exactly the kind of wrong
# question that teaches a reviewer to skim the list.
APS_CONDITIONAL_CLAUSES = {
    "status_certificate": ("condominium", "condo corporation",
                           "common elements", "declaration and by-laws"),
}

APS_LABELS = {
    "purchase_price":         "Purchase Price",
    "deposit":                "Deposit & Trust Obligation (REBBA / Trust Account)",
    "irrevocable":            "Irrevocable Date",
    "completion_date":        "Completion Date",
    "requisition_date":       "Requisition Date",
    "conditions":             "Conditions & Waiver Mechanism",
    "title":                  "Title & Permitted Encumbrances",
    "chattels_fixtures":      "Chattels Included / Fixtures Excluded",
    "hst":                    "HST Treatment",
    "adjustments":            "Statement of Adjustments",
    "inspection":             "Home Inspection Condition",
    "status_certificate":     "Status Certificate (condominium)",
    "uffi_warranty":          "UFFI Warranty",
    "notices":                "Notices & Delivery Method",
    "survey_title_documents": "Survey / Title Documents Delivery",
    "residency_declaration":  "Residency (Income Tax Act s.116)",
}

APS_KEYWORDS = {
    "purchase_price":     ["purchase price", "the price of", "dollars (cdn"],
    "deposit":            ["deposit", "trust account", "in trust", "deposit holder"],
    "irrevocable":        ["irrevocable", "open for acceptance", "until 11:59"],
    "completion_date":    ["completion date", "closing date", "shall be completed"],
    "requisition_date":   ["requisition date", "requisition", "title search"],
    "conditions":         ["conditional upon", "condition precedent", "waive",
                           "notice of fulfilment", "true condition"],
    "title":              ["good and marketable title", "free from all",
                           "encumbrance", "easement", "restrictive covenant"],
    "chattels_fixtures":  ["chattels included", "fixtures excluded",
                           "rental items", "included in the purchase price"],
    "hst":                ["hst", "harmonized sales tax", "included in the purchase price"],
    "adjustments":        ["adjustment", "apportioned", "statement of adjustments",
                           "realty taxes"],
    "inspection":         ["inspection", "home inspector", "inspect the property"],
    "status_certificate": ["status certificate", "declaration and by-laws",
                           "condominium corporation"],
    "uffi_warranty":      ["uffi", "urea formaldehyde"],
    "notices":            ["notice", "delivered", "facsimile", "email",
                           "deemed received"],
    "survey_title_documents": [
        "survey", "title documents", "deeds", "title deed",
        "production of any title", "abstract", "proof of title",
        # The article varies: "in the Seller's possession" and
        # "in Seller's possession" are both standard, and matching
        # only one reported a correctly drafted clause as missing.
        "seller's possession", "vendor's possession",
        "documents and discharge",
    ],
    "residency_declaration": ["not a non-resident", "residency",
                              "income tax act", "section 116"],
}


# ══════════════════════════════════════════════════════════════
# Commercial lease
# ══════════════════════════════════════════════════════════════
COMMERCIAL_LEASE_CLAUSES = [
    "premises", "term_renewal", "base_rent", "additional_rent", "use_clause",
    "assignment_sublet", "repair_maintenance", "insurance", "indemnity",
    "default_remedies", "quiet_enjoyment", "fixtures_restoration",
    "environmental", "relocation", "estoppel_certificate",
]

COMMERCIAL_LEASE_LABELS = {
    "premises":               "Description of Premises & Rentable Area",
    "term_renewal":           "Term & Renewal Options",
    "base_rent":              "Base Rent & Escalation",
    "additional_rent":        "Additional Rent / CAM & Operating Costs",
    "use_clause":             "Permitted Use & Exclusivity",
    "assignment_sublet":      "Assignment & Subletting",
    "repair_maintenance":     "Repair & Maintenance Obligations",
    "insurance":              "Insurance & Waiver of Subrogation",
    "indemnity":              "Indemnity",
    "default_remedies":       "Default & Landlord Remedies",
    "quiet_enjoyment":        "Quiet Enjoyment",
    "fixtures_restoration":   "Fixtures & Restoration on Surrender",
    "environmental":          "Environmental Compliance",
    "relocation":             "Relocation Rights",
    "estoppel_certificate":   "Estoppel Certificate & Subordination",
}

COMMERCIAL_LEASE_KEYWORDS = {
    "premises":             ["the premises", "rentable area", "leased premises"],
    "term_renewal":         ["term of", "renewal", "option to extend"],
    "base_rent":            ["base rent", "minimum rent", "annual rent"],
    "additional_rent":      ["additional rent", "operating costs", "common area",
                             "cam", "realty taxes"],
    "use_clause":           ["permitted use", "shall use the premises",
                             "exclusive use"],
    "assignment_sublet":    ["assign", "sublet", "sublease"],
    "repair_maintenance":   ["repair", "maintain", "good repair"],
    "insurance":            ["insurance", "insured", "subrogation"],
    "indemnity":            ["indemnify", "hold harmless"],
    "default_remedies":     ["event of default", "re-enter", "distress",
                             "terminate the lease"],
    "quiet_enjoyment":      ["quiet enjoyment", "peaceably"],
    "fixtures_restoration": ["trade fixtures", "restore the premises",
                             "surrender"],
    "environmental":        ["environmental", "hazardous", "contaminant"],
    "relocation":           ["relocate", "substitute premises"],
    "estoppel_certificate": ["estoppel", "subordinat", "attorn"],
}


# ══════════════════════════════════════════════════════════════
# Employment agreement (Ontario)
# ══════════════════════════════════════════════════════════════
EMPLOYMENT_CLAUSES = [
    "position_duties", "compensation", "benefits", "vacation", "hours_overtime",
    "probation", "termination_without_cause", "termination_with_cause",
    "confidentiality", "ip_assignment", "non_solicit", "esa_savings",
    "governing_law",
]

EMPLOYMENT_LABELS = {
    "position_duties":           "Position & Duties",
    "compensation":              "Compensation",
    "benefits":                  "Benefits",
    "vacation":                  "Vacation (ESA minimum)",
    "hours_overtime":            "Hours of Work & Overtime",
    "probation":                 "Probationary Period",
    "termination_without_cause": "Termination Without Cause & Notice Entitlement",
    "termination_with_cause":    "Termination With Cause",
    "confidentiality":           "Confidentiality",
    "ip_assignment":             "Intellectual Property Assignment",
    "non_solicit":               "Non-Solicitation",
    "esa_savings":               "ESA Savings Provision",
    "governing_law":             "Governing Law",
}

EMPLOYMENT_KEYWORDS = {
    "position_duties":           ["position of", "duties", "job title",
                                  "report to"],
    "compensation":              ["salary", "compensation", "base pay",
                                  "per annum"],
    "benefits":                  ["benefits", "group insurance", "pension",
                                  "rrsp"],
    "vacation":                  ["vacation", "vacation pay"],
    "hours_overtime":            ["hours of work", "overtime"],
    "probation":                 ["probation", "probationary"],
    "termination_without_cause": ["without cause", "notice of termination",
                                  "pay in lieu"],
    "termination_with_cause":    ["for cause", "just cause", "wilful misconduct"],
    "confidentiality":           ["confidential"],
    "ip_assignment":             ["intellectual property", "inventions",
                                  "work product", "moral rights"],
    "non_solicit":               ["solicit", "non-solicitation"],
    "esa_savings":               ["employment standards act", "esa",
                                  "minimum standards", "greater of"],
    "governing_law":             ["governed by the laws", "governing law"],
}


# ══════════════════════════════════════════════════════════════
# Non-disclosure agreement
# ══════════════════════════════════════════════════════════════
NDA_CLAUSES = [
    "definition_confidential", "permitted_use", "exclusions", "term_duration",
    "return_destruction", "compelled_disclosure", "no_licence", "remedies",
    "governing_law",
]

NDA_LABELS = {
    "definition_confidential": "Definition of Confidential Information",
    "permitted_use":           "Permitted Use & Need-to-Know",
    "exclusions":              "Standard Exclusions",
    "term_duration":           "Term & Survival of Obligations",
    "return_destruction":      "Return or Destruction of Materials",
    "compelled_disclosure":    "Compelled Disclosure Carve-out",
    "no_licence":              "No Licence or Ownership Transfer",
    "remedies":                "Injunctive Relief",
    "governing_law":           "Governing Law",
}

NDA_KEYWORDS = {
    "definition_confidential": ["confidential information means",
                                "means any information"],
    "permitted_use":           ["solely for", "permitted purpose",
                                "need to know"],
    "exclusions":              ["publicly available", "independently developed",
                                "rightfully received", "already known"],
    "term_duration":           ["survive", "for a period of", "term of this"],
    "return_destruction":      ["return or destroy", "destruction", "upon request"],
    "compelled_disclosure":    ["required by law", "court order", "compelled"],
    "no_licence":              ["no licence", "no license", "no rights are granted"],
    "remedies":                ["injunctive", "irreparable harm",
                                "equitable relief"],
    "governing_law":           ["governed by the laws", "governing law"],
}


# ══════════════════════════════════════════════════════════════
# Construction contract (Ontario)
# ══════════════════════════════════════════════════════════════
CONSTRUCTION_CLAUSES = [
    "scope_of_work", "contract_price", "payment_schedule", "prompt_payment",
    "holdback", "change_orders", "delay_extension", "substantial_performance",
    "warranty_deficiency", "insurance_bonding", "liens", "dispute_adjudication",
    "termination_suspension",
]

CONSTRUCTION_LABELS = {
    "scope_of_work":          "Scope of Work & Specifications",
    "contract_price":         "Contract Price",
    "payment_schedule":       "Payment Schedule",
    "prompt_payment":         "Prompt Payment (Construction Act)",
    "holdback":               "Statutory Holdback",
    "change_orders":          "Change Orders & Extras",
    "delay_extension":        "Delay & Extension of Time",
    "substantial_performance": "Substantial Performance & Certification",
    "warranty_deficiency":    "Warranty & Deficiency Period",
    "insurance_bonding":      "Insurance & Bonding",
    "liens":                  "Construction Liens",
    "dispute_adjudication":   "Dispute Resolution & Interim Adjudication",
    "termination_suspension": "Termination & Suspension",
}

CONSTRUCTION_KEYWORDS = {
    "scope_of_work":          ["scope of work", "specifications", "the work"],
    "contract_price":         ["contract price", "stipulated price",
                               "cost plus"],
    "payment_schedule":       ["progress payment", "payment schedule",
                               "proper invoice"],
    "prompt_payment":         ["prompt payment", "28 days", "twenty-eight days"],
    "holdback":               ["holdback", "10%", "ten percent"],
    "change_orders":          ["change order", "change directive", "extras"],
    "delay_extension":        ["delay", "extension of time", "force majeure"],
    "substantial_performance": ["substantial performance", "certificate of"],
    "warranty_deficiency":    ["warranty", "deficiency", "defects"],
    "insurance_bonding":      ["insurance", "bond", "performance bond"],
    "liens":                  ["lien", "construction lien"],
    "dispute_adjudication":   ["adjudication", "arbitration", "dispute"],
    "termination_suspension": ["terminate", "suspend the work"],
}


# ══════════════════════════════════════════════════════════════
# Independent contractor agreement
# ══════════════════════════════════════════════════════════════
CONTRACTOR_CLAUSES = [
    "services", "fees_payment", "independent_status", "term_termination",
    "ip_ownership", "confidentiality", "insurance_indemnity", "expenses",
    "governing_law",
]

CONTRACTOR_LABELS = {
    "services":            "Description of Services",
    "fees_payment":        "Fees & Payment Terms",
    "independent_status":  "Independent Contractor Status (misclassification risk)",
    "term_termination":    "Term & Termination",
    "ip_ownership":        "Intellectual Property Ownership",
    "confidentiality":     "Confidentiality",
    "insurance_indemnity": "Insurance & Indemnity",
    "expenses":            "Expenses",
    "governing_law":       "Governing Law",
}

CONTRACTOR_KEYWORDS = {
    "services":            ["the services", "scope of services", "deliverables"],
    "fees_payment":        ["fees", "invoice", "payment", "hourly rate"],
    "independent_status":  ["independent contractor", "not an employee",
                            "no employment relationship"],
    "term_termination":    ["term of this agreement", "terminate", "notice"],
    "ip_ownership":        ["intellectual property", "work product",
                            "assigns all right"],
    "confidentiality":     ["confidential"],
    "insurance_indemnity": ["insurance", "indemnify"],
    "expenses":            ["expenses", "reimburse"],
    "governing_law":       ["governed by the laws", "governing law"],
}


# ══════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════
PROFILES = {
    "Purchase Agreement": {
        "clauses": APS_CLAUSES, "labels": APS_LABELS, "keywords": APS_KEYWORDS,
    },
    "Agreement of Purchase and Sale": {
        "clauses": APS_CLAUSES, "labels": APS_LABELS, "keywords": APS_KEYWORDS,
    },
    "Commercial Lease": {
        "clauses": COMMERCIAL_LEASE_CLAUSES, "labels": COMMERCIAL_LEASE_LABELS,
        "keywords": COMMERCIAL_LEASE_KEYWORDS,
    },
    "Employment Agreement": {
        "clauses": EMPLOYMENT_CLAUSES, "labels": EMPLOYMENT_LABELS,
        "keywords": EMPLOYMENT_KEYWORDS,
    },
    "Non-Disclosure Agreement": {
        "clauses": NDA_CLAUSES, "labels": NDA_LABELS, "keywords": NDA_KEYWORDS,
    },
    "Construction Contract": {
        "clauses": CONSTRUCTION_CLAUSES, "labels": CONSTRUCTION_LABELS,
        "keywords": CONSTRUCTION_KEYWORDS,
    },
    "Independent Contractor Agreement": {
        "clauses": CONTRACTOR_CLAUSES, "labels": CONTRACTOR_LABELS,
        "keywords": CONTRACTOR_KEYWORDS,
    },
}

# Types where the general commercial checklist genuinely is the
# right list. Everything not here and not in PROFILES gets no
# missing-clause findings at all.
COMMERCIAL_TYPES = frozenset({
    "Master Services Agreement", "Consulting Agreement",
    "Software License Agreement", "Distribution Agreement",
    "Supply Agreement", "Partnership Agreement", "Shareholder Agreement",
    "Franchise Agreement", "Service Agreement", "SaaS Agreement",
})


def register():
    """Add these profiles to the rule engine's registry."""
    rules_engine.CONTRACT_TYPE_PROFILES.update(PROFILES)
    return sorted(rules_engine.CONTRACT_TYPE_PROFILES)


def has_checklist(contract_type: str) -> bool:
    """Should a missing-clause checklist run for this type at all?

    False means we stay silent rather than measuring the document
    against a list that was written for something else.
    """
    if not contract_type:
        return False
    return (contract_type in rules_engine.CONTRACT_TYPE_PROFILES
            or contract_type in COMMERCIAL_TYPES)


register()
